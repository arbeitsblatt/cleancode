# 第7章 异常处理

> 前置说明：本书原版基于Java异常体系，**Go没有try-catch，用error返回值+panic/recover机制**，本章最大的价值不是照搬Java抛异常写法，而是一套「错误处理的设计思想」，非常适合你日常Go重构、团队规范落地。
> 核心一句话：**异常（错误）本身是独立的关注点，不要把正常业务逻辑和错误处理代码搅在一起；错误要清晰、有上下文、不吞错、不污染主流程。**

## 一、原文核心要点拆解

### 1. 用异常代替错误码（思想迁移到Go）
原版：不要返回错误码，优先抛出异常，避免主流程被大量if判断打断。
Go翻译：
❌ 老式写法：同时返回一个状态码 `code int`，再返回data，到处 `if code !=0`，主流程碎片化。
✅ Go正确思路：优先用 `(data, err)` 作为标准返回；**把正常逻辑和错误分支分开**，主流程一眼能看懂成功路径。

> 注意：Go不是抛弃错误返回，而是吸收本章思想：错误是一个独立分支，不要让正常业务逻辑淹没在层层错误判断里。

### 2. 先捕获异常，再处理；不要嵌套深层异常
原版：不要在深层到处捕获，向上抛出，在合适的统一层处理。
Go翻译：

- 底层函数只**包装错误、追加上下文**，不要随意打日志、不要随意返回给前端；
- 上层（handler/service入口）统一做：日志打印、告警、转换成对外响应；
- 禁止：深层函数里 `if err != nil { log.Error; return }` 到处散落日志，导致同一条错误重复打印、上下文割裂。

### 3. 提供异常上下文（错误要带信息，而不是裸error）
坏：`return fmt.Errorf("失败")`，线上出问题根本不知道是哪个uid、哪个请求、哪一步失败。
好：给错误附加上下文：uid、orderId、请求链路id、操作动作；Go里用 `fmt.Errorf("xxx: %w", err)` 包装，保留原始错误（wrap）。

### 4. 定义异常分类（自定义错误类型）
不要全部用匿名字符串error。

- 业务类错误：参数非法、余额不足、状态不允许操作（可预期业务错误，对外返回友好提示，不需要告警）
- 系统类错误：数据库连接失败、第三方rpc超时、网络异常（不可预期，需要告警）
Go：可以自定义error结构体，实现error接口，区分业务错误和系统错误，上层可以用 `errors.As` 判断类型做差异化处理。

### 5. 不要忽略异常（不要吞错）
❌ `_, err := xxx(); err != nil {}` 空捕获、直接丢弃错误。
❌ `_ , _ := xxx()` 直接丢弃返回的error。

> 只有你明确理解：这个调用失败完全不影响后续流程、且失败无任何业务影响，才可以选择性忽略，并且必须加注释说明为什么忽略。

### 6. 不要返回null / nil陷阱（Go对应nil指针、nil error大坑）
原版重点：返回null会让上层到处判空，大量防御代码，极易空指针崩溃。
Go特有坑：**error是interface，nil interface ≠ nil concrete type**

```go
var err error
var e *BizError = nil
err = e
fmt.Println(err == nil) // false！经典坑
```
这是Go团队代码高频翻车点，本章思想在这里高度契合：不要设计容易让上层误判nil的返回值。

### 7. panic & recover 的边界（Go专属补充）
本章的异常是「可预期业务错误」，**panic只用来处理真正不可恢复的程序bug，绝对不能当做业务流程的错误返回**。
业务校验失败、余额不足、参数错误：一律return error；
数组越界、配置缺失、依赖初始化失败这类致命问题，才考虑panic；recover只放在框架层（http中间件、goroutine顶层）兜底，业务代码禁止到处recover。

## 二、Mermaid时序图：错误链路 坏版本 vs 规范链路

```mermaid
sequenceDiagram
    participant 客户端
    participant HttpHandler
    participant OrderService
    participant OrderRepo
    participant DB
    Note over 客户端,DB: ❌ 坏链路：底层到处打日志、裸错误、吞错
    客户端->>HttpHandler: 创建订单
    HttpHandler->>OrderService: CreateOrder()
    OrderService->>OrderRepo: Save()
    OrderRepo->>DB: insert
    DB-->>OrderRepo: 返回sql错误
    OrderRepo-->>OrderService: return fmt.Errorf("db fail")
    Note over OrderService: log.Error("保存失败")
    OrderService-->>HttpHandler: return err
    Note over HttpHandler: log.Error("创建订单失败")
    HttpHandler-->>客户端: 500 失败
    Note over 客户端,DB: ✅ 规范链路：底层包装上下文，上层统一处理日志/响应
    客户端->>HttpHandler: 创建订单
    HttpHandler->>OrderService: CreateOrder()
    OrderService->>OrderRepo: Save()
    OrderRepo->>DB: insert
    DB-->>OrderRepo: sql原始err
    OrderRepo-->>OrderService: return fmt.Errorf("repo save order[%d]: %w", orderId, err)
    OrderService-->>HttpHandler: return err
    Note over HttpHandler: 统一日志 + 链路ID + errors.As 判断错误类型
    alt 业务错误
        HttpHandler-->>客户端: 返回业务提示码
    else 系统错误
        Note over HttpHandler: 上报告警
        HttpHandler-->>客户端: 返回服务异常
    end
```

## 三、Go正反示例

### 示例1：反面写法（裸错误、底层打日志、吞错、缺少上下文）

```go
func SaveOrder(order *Order) error {
	_, err := db.Exec("insert ...")
	if err != nil {
		log.Printf("保存失败") // 底层打日志，重复日志
		return fmt.Errorf("失败") // 无订单ID，无原始错误
	}
	return nil
}

func CreateOrder(uid int64) error {
	order := buildOrder(uid)
	err := SaveOrder(order)
	if err != nil {
		log.Printf("下单失败")
		return err
	}
	return nil
}
```

### 示例2：重构后（包装上下文，分层职责清晰）

```go
import (
	"errors"
	"fmt"
)

// BizError 自定义业务错误类型
type BizError struct {
	Code    int
	Message string
}

func (e *BizError) Error() string {
	return fmt.Sprintf("[%d]%s", e.Code, e.Message)
}

func SaveOrder(order *Order) error {
	_, err := db.Exec("insert ...")
	if err != nil {
		// 追加上下文，保留原始错误
		return fmt.Errorf("repo save order id=%d: %w", order.ID, err)
	}
	return nil
}

func CreateOrder(uid int64) error {
	order := buildOrder(uid)
	if order.Amount <= 0 {
		// 业务错误，返回自定义类型
		return &BizError{Code: 40001, Message: "订单金额不能小于等于0"}
	}
	err := SaveOrder(order)
	if err != nil {
		return fmt.Errorf("service create order uid=%d: %w", uid, err)
	}
	return nil
}

// handler层统一处理
func OrderHandler(c *gin.Context) {
	uid := c.GetInt64("uid")
	err := CreateOrder(uid)
	if err != nil {
		var be *BizError
		if errors.As(err, &be) {
			c.JSON(200, gin.H{"code": be.Code, "msg": be.Message})
			return
		}
		// 系统异常，告警+日志
		log.Errorw("create order failed", "uid", uid, "err", err)
		// 上报告警
		c.JSON(500, gin.H{"code": 500, "msg": "服务异常"})
		return
	}
	c.JSON(200, gin.H{"code":0, "msg":"ok"})
}
```

### 示例3：错误吞掉的高危反例（评审必须拦截）

```go
// ❌ 错误被静默丢弃，故障难以排查
func SomeFunc() {
	_ = SaveOrder(order) 
}
// ✅ 必须加注释说明为什么可以忽略，否则禁止
func SomeFunc() {
	// 这里是异步补偿标记，失败不阻塞主流程，后续定时任务会重试
	_ = MarkOrderAsync(order.ID)
}
```

## 四、Mermaid流程图：Go错误处理自检流程

```mermaid
flowchart TD
    A[函数执行失败] --> B{是可预期业务错误？}
    B -->|是| C[构造BizError，带上业务码、提示文案]
    B -->|否| D[包装原始error，追加业务上下文 %w]
    C & D --> E[返回上层，本层不打印日志]
    E --> F{到达入口层（handler/任务入口）?}
    F -->|是| G[打印完整日志、链路ID]
    G --> H{判断错误类型}
    H -->|业务错误| I[返回友好业务提示，不上告警]
    H -->|系统错误| J[触发监控告警，返回服务异常]
    F -->|否| K[继续向上透传包装]
    L[想忽略error?] --> M{是否有明确理由}
    M -->|是| N[_忽略 + 注释说明]
    M -->|否| O[必须接收并处理error，禁止丢弃]
```

## 五、团队可直接落地的规范条款（Go代码评审清单）

1. 分层原则：repo/model层只包装错误上下文，**不打印error日志**；日志、告警统一收敛在入口（http handler、cron任务、消费入口）；
2. 所有跨层返回错误，使用 `%w` wrap 原始错误，上层支持 `errors.Is / errors.As` 判断；
3. 区分业务错误/系统错误：业务错误使用自定义error结构体，对外返回定制code，不触发告警；数据库、RPC、网络异常属于系统错误，必须告警；
4. 禁止裸字符串错误 `return fmt.Errorf("失败")`，必须带上关键标识：uid、orderId、traceId；
5. 禁止无注释丢弃error；`_` 接收error必须在旁边注释丢弃理由，评审重点检查；
6. 业务逻辑严禁使用panic/recover做正常错误分支；recover仅在框架中间件顶层兜底，业务代码不写recover；
7. 警惕nil error interface陷阱，不要直接返回结构体指针给error接口。

## 六、费曼自检问题（读完自测）

1. 《代码整洁之道》原版是Java异常体系，放到Go里，为什么不能直接照搬try-catch思路？本章核心思想在Go里如何落地？
2. 什么时候在底层打日志是错的？统一在入口处理错误的好处是什么？
3. `errors.Is` 和 `errors.As` 分别解决什么问题，包装error时为什么要用 `%w`？
4. 说说Go里nil error的经典坑，怎么规避？
5. 什么场景允许忽略error，什么场景绝对不能吞错？
