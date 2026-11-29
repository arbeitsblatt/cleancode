# 第8章 边界

> 原书核心主旨：**代码很少孤立存在，总会依赖第三方库、外部接口、上游服务、数据库、SDK。边界就是我们的代码和外部世界的接缝；接缝最容易腐化、泄露细节、失控。本章教我们隔离边界、保护内部业务不受外部变化冲击。**

## 一、本章核心要点清单（先建立认知）

1. **边界的本质：两个世界的契约**
内部世界：我们自己写的业务代码，遵循我们的命名、错误、抽象规范，可控。
外部世界：第三方包、HTTP接口、gRPC服务、MySQL、Redis、云SDK、开源组件，它的设计、版本、异常、API风格不受我们控制。
✅ 核心原则：**不要让外部细节渗透进业务核心**。业务代码不应该直接依赖外部原始类型、原始返回结构、奇怪的错误码。

2. **边界的典型风险（团队重构高频踩坑）**

    - 外部SDK结构体直接在业务函数入参/返回值到处传递 → SDK升级，全业务代码要改
    - 外部接口返回字段直接透传给上层，没有校验、没有适配层
    - 外部库的异常（Go里error、panic）直接向上冒泡，业务不知道怎么处理
    - 混用多个版本的外部依赖，边界逻辑散落在各个业务函数，没有收口
3. **边界隔离方案（原书方案转Go工程实践）**

    - 适配层（Adapter / Repository / Client Wrapper）：包装外部依赖，对外输出**属于我们系统的模型、error、接口**
    - 翻译层：外部DTO ↔ 内部Domain Model，字段映射、类型转换、默认值、合法性校验统一放在边界
    - 防腐层（Anticorruption Layer，ACL，DDD概念，本章思想同源）：隔离外部模型污染领域模型
    - 测试策略：边界代码单独测；业务代码mock边界，不依赖真实外部服务
4. **边界的测试思想**
边界代码分两类：

    - 薄适配层：集成测试，连真实外部依赖，验证契约
    - 业务层：单元测试，mock适配层接口，完全脱离外部依赖
5. **边界不要过度抽象**
重点提醒（原书反误区）：**不是所有外部依赖都要上复杂ACL**。如果外部依赖稳定、API几乎不会变，简单包装即可；只有不稳定、经常变更、语义和业务差异大的外部系统，才需要厚重防腐层。过早抽象也是坏代码。

## 二、Mermaid 时序图：无边界（坏写法）调用链路

```mermaid
sequenceDiagram
    participant Svc as Svc
    participant 外部SDK
    participant 第三方服务
    Note over Svc,第三方服务: 坏：业务直接持有外部SDK类型、直接调用
    Svc->>外部SDK: sdk.Query(req *sdk.OriginalReq)
    外部SDK->>第三方服务: HTTP/gRPC请求
    第三方服务-->>外部SDK: 返回原始resp + 特殊错误码
    外部SDK-->>Svc: return (*sdk.Resp, error)
    Note right of Svc: 业务直接读取sdk.Resp字段<br/>判断sdk专属错误码<br/>SDK升级 → 所有业务代码修改
```

## 三、Mermaid 时序图：带边界适配层（整洁写法）调用链路

```mermaid
sequenceDiagram
    participant Svc as Svc（领域层）
    participant 边界适配层 ClientWrapper
    participant 外部SDK
    participant 第三方服务
    Note over Svc,第三方服务: 好：业务只依赖【我们自己定义的接口&模型】
    Svc->>边界适配层 ClientWrapper: Query(ctx, domain.QueryParam)
    边界适配层 ClientWrapper->>边界适配层 ClientWrapper: 领域模型 → SDK原始Req转换、参数校验
    边界适配层 ClientWrapper->>外部SDK: sdk.Query(sdkReq)
    外部SDK->>第三方服务: HTTP/gRPC请求
    第三方服务-->>外部SDK: 原始resp、原始error
    外部SDK-->>边界适配层 ClientWrapper: sdkResp, rawErr
    边界适配层 ClientWrapper->>边界适配层 ClientWrapper: SDK resp → 领域Model映射<br/>原始error翻译成系统定义error<br/>过滤脏字段、补默认值
    边界适配层 ClientWrapper-->>Svc: (*domain.Result, error)
    Note right of Svc: 业务完全不知道SDK存在<br/>SDK升级只改适配层一处
```

## 四、Go正反示例（业务对接第三方支付SDK场景，贴近你日常开发）

### ❌ 反面：无边界隔离，SDK结构污染业务（重构噩梦）

```go
package service

import (
	"context"
	"third-pay-sdk" // 外部第三方SDK，不受我们控制
)

// 业务函数直接使用SDK原生结构体
func CreateOrder(ctx context.Context, userID int64, amount int64) (*thirdpay.PayResp, error) {
	req := &thirdpay.PayReq{
		OutTradeNo: "",
		TotalFee:   amount,
		// ...SDK一堆字段
	}
	resp, err := thirdpay.Create(ctx, req)
	if err != nil {
		// 业务到处写SDK专属错误判断
		if err == thirdpay.ErrSignFail {
			return nil, err
		}
		return nil, err
	}
	// 上层调用方直接读取 resp.ThirdTradeNo、resp.RawExtra
	return resp, nil
}
```

问题清单：

1. 所有上层调用方都要import第三方SDK包
2. SDK结构体到处传递，SDK字段改名/废弃，全局搜索修改
3. 错误是SDK原生error，后续想切换支付渠道（微信→支付宝），业务代码大面积改动
4. 没有统一校验、字段清洗逻辑，每个调用点各自处理

### ✅ 正面：边界适配层隔离（整洁边界写法）

第一步：先定义**属于我们系统的内部模型、接口**（业务只依赖这一层）

```go
package boundary // 边界包，防腐层

import (
	"context"
	"errors"
	"third-pay-sdk"
)

// 内部领域模型，和外部SDK解耦
type PayRequest struct {
	TradeNo string
	Amount  int64
	Subject string
}
type PayResult struct {
	TradeNo     string
	ChannelNo   string // 渠道单号
	Status      string
	RawExtra    map[string]any // 原始扩展信息，收敛在边界，业务尽量少碰
}

// 我们自己定义的业务错误，不是SDK错误
var ErrPaySignFailed = errors.New("pay: sign verify failed")
var ErrPayTimeout = errors.New("pay: channel timeout")

// PayClient 边界接口，业务依赖这个抽象，不依赖SDK
type PayClient interface {
	Create(ctx context.Context, req PayRequest) (*PayResult, error)
}

// SdkPayClient 是接口实现，内部持有第三方SDK
type SdkPayClient struct {
	rawClient *thirdpay.Client
}

func NewSdkPayClient(raw *thirdpay.Client) PayClient {
	return &SdkPayClient{rawClient: raw}
}

// Create：边界翻译逻辑全部收敛在这里
func (c *SdkPayClient) Create(ctx context.Context, req PayRequest) (*PayResult, error) {
	// 1. 内部模型 → SDK模型（翻译层）
	sdkReq := &thirdpay.PayReq{
		OutTradeNo: req.TradeNo,
		TotalFee:   req.Amount,
		Subject:    req.Subject,
	}
	sdkResp, rawErr := c.rawClient.Create(ctx, sdkReq)
	if rawErr != nil {
		// 2. SDK原生error翻译成系统标准error，收口
		if errors.Is(rawErr, thirdpay.ErrSignFail) {
			return nil, ErrPaySignFailed
		}
		if errors.Is(rawErr, thirdpay.ErrTimeout) {
			return nil, ErrPayTimeout
		}
		return nil, rawErr
	}
	// 3. SDK返回 → 内部领域模型，过滤、清洗、映射
	res := &PayResult{
		TradeNo:   sdkResp.OutTradeNo,
		ChannelNo: sdkResp.TradeNo,
		Status:    mapSdkStatus(sdkResp.Status),
	}
	return res, nil
}

func mapSdkStatus(sdkStatus string) string {
	// 渠道状态码翻译，只改这里
	switch sdkStatus {
	case "SUCCESS":
		return "paid"
	case "PENDING":
		return "pending"
	default:
		return "unknown"
	}
}
```

业务service层调用，**完全看不到第三方SDK**：

```go
package service

import (
	"context"
	"your-project/boundary"
)

type OrderService struct {
	payClient boundary.PayClient // 依赖抽象接口
}

func (s *OrderService) CreatePayOrder(ctx context.Context, uid int64, amount int64) (*boundary.PayResult, error) {
	// 业务只操作内部模型、内部错误
	payReq := boundary.PayRequest{
		TradeNo: "xxx",
		Amount:  amount,
		Subject: "商品订单",
	}
	return s.payClient.Create(ctx, payReq)
}
```

优势：

- 后续切换支付渠道，只新增一个`AliPayClient`实现`PayClient`接口，业务一行不动
- SDK升级、字段调整，只修改`boundary`包内适配代码
- 单元测试业务时，直接mock`PayClient`，不需要真实第三方SDK

## 五、Mermaid 流程图：边界代码分层 & 测试策略

```mermaid
flowchart LR
    A[业务/领域Service] --> B[边界抽象接口]
    B --> C[适配实现：SDK/HTTP/gRPC包装]
    C --> D[外部依赖：SDK、第三方服务、DB]
    subgraph 测试策略
        T1[业务单元测试: mock B层，不碰外部]
        T2[边界集成测试: 真实调用D，验证契约]
    end
```

## 六、团队可直接落地的Go代码规范条款（本章产出，可放进团队规范文档）

1. 外部依赖原始结构体（SDK、第三方DTO）**禁止作为入参、返回值穿透到domain/service层**，只允许在boundary/adapter包内使用。
2. 外部错误不直接向上抛出，边界层统一翻译为项目自定义error、错误码。
3. 边界包职责单一：模型转换、参数校验、错误翻译、字段清洗、默认值填充；**不要在适配层写业务规则**（业务规则放service）。
4. 依赖抽象：业务依赖interface，而不是具体SDK实现，方便mock、替换渠道。
5. 区分包装力度：稳定的基础组件（标准库、成熟稳定SDK）轻包装即可；外部业务服务、经常变更的第三方接口，必须做防腐适配层。
6. 边界代码集中放独立包：`internal/adapter/xxx` / `internal/boundary/xxx`，不要散落在各个业务包。
7. 边界必须有契约文档：记录外部入出参映射、错误映射、版本兼容策略。

## 七、费曼自检问题（读完本章，试着口头讲清楚）

1. 什么是代码边界？边界腐化通常是怎么发生的？用你日常对接第三方SDK的例子说明。
2. 适配层（防腐层）应该放什么逻辑？**绝对不能放什么逻辑？**
3. 什么时候只需要简单包装，什么时候需要厚重的防腐层？怎么避免过早抽象？
4. 业务单元测试和边界集成测试的分工是什么？为什么业务层要mock边界？
5. 如果现在要把项目里一处直接透传SDK结构体的代码重构，你的改造步骤是什么？
