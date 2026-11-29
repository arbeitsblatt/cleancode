# 第9章 单元测试

> 原书核心主旨：**整洁的代码离不开整洁的测试。测试不是二等公民，测试和生产代码同等重要；测试也有自己的整洁原则，测试腐化会和生产代码腐化互相放大，最终让团队不敢改代码。本章核心：TDD三定律、测试整洁、FIRST原则、测试和生产代码的关系。**

## 一、本章核心要点清单

1. **TDD 三定律（原书基石，团队落地最容易忽略）**
定律1：在编写不能通过的单元测试前，不可编写生产代码。
定律2：只可编写刚好无法通过的单元测试，不能编译也算不通过。
定律3：只可编写刚好足以通过当前失败测试的生产代码。

> 大白话：测试先行、小步迭代，不是写完业务再补测试。

2. **测试的价值，不止是找Bug**

    - 文档：干净的测试是最好的可运行文档
    - 安全网：重构的底气，改代码后快速反馈
    - 设计驱动力：为了好测试，倒逼生产代码解耦、抽象、依赖倒置（和上一章边界层呼应）
3. **FIRST 原则（整洁单元测试判定标尺）**

    - **F Fast 快速**：单元测试要快，毫秒级。慢测试没人愿意跑、CI会崩；外部依赖（DB、Redis、第三方接口）全部Mock，留给集成测试。
    - **I Independent 独立**：测试用例之间互不依赖，顺序无关，单独跑任意一条都能过，不能有测试前置脏数据残留。
    - **R Repeatable 可重复**：任何环境、任何人、任意次数执行，结果一致；不能依赖本机特定数据、网络、时间。
    - **S Self-validating 自校验**：测试必须自动断言，不能人工看日志判断成功失败；输出只有 pass / fail。
    - **T Timely 及时**：测试和生产代码同步写，不要堆积到后期补，后期补的测试往往敷衍、覆盖薄弱。
4. **测试腐化的典型现象（团队高频痛点）**

    - 测试巨大、超长setup，一个测试里面塞N个断言，分不清测什么
    - 测试和实现细节强绑定：改内部私有变量、调整内部逻辑，一堆测试挂掉，但业务行为没变
    - 大量复制粘贴setup代码，修改一个参数，几十个测试同步改
    - 测试里面混杂业务逻辑，测试本身也有bug，不敢相信测试结果
    - 为了写测试，给生产代码开后门（导出不需要导出的变量、函数）
5. **整洁测试的写法：构造-操作-校验（Arrange-Act-Assert，AAA）**
每一个测试函数清晰分成三块，不要混杂在一起：

    - Arrange：构造夹具、准备入参、mock依赖
    - Act：执行待测试函数（只做一次核心调用）
    - Assert：校验结果、错误、状态
6. **误区划重点（原书重点纠偏）**
❌ 不是测试越多越好，**测试要测行为，不测实现**
❌ 追求100%覆盖率不等于代码整洁，无效覆盖率毫无意义
❌ 单元测试 ≠ 集成测试：单元测逻辑；集成测边界、外部契约（和第8章边界章节联动）

## 二、Mermaid时序图：腐化测试链路（坏模式）

```mermaid
sequenceDiagram
    participant 开发
    participant 超大Test函数
    participant 生产Service
    participant 真实DB
    participant 第三方SDK
    Note over 开发,第三方SDK: 坏：单元测试直接依赖外部资源、多断言耦合实现
    开发->>超大Test函数: Run()
    超大Test函数->>真实DB: 建表、插入测试数据
    超大Test函数->>第三方SDK: 发起真实调用
    超大Test函数->>生产Service: 执行A逻辑
    超大Test函数-->>超大Test函数: 断言A结果
    超大Test函数->>生产Service: 执行B逻辑
    超大Test函数-->>超大Test函数: 断言B结果
    超大Test函数->>生产Service: 执行C逻辑
    超大Test函数-->>超大Test函数: 断言C结果
    Note right of 超大Test函数: 改内部实现，整个测试炸掉<br/>跑的很慢，CI经常超时<br/>用例互相污染数据
```

## 三、Mermaid时序图：整洁单元测试链路（AAA+Mock，好模式）

```mermaid
sequenceDiagram
    participant 开发
    participant 独立Test用例
    participant Mock边界Client
    participant 生产Service
    Note over 开发,生产Service: 好：每个用例独立，mock外部依赖，只验证对外行为
    开发->>独立Test用例: Run()
    独立Test用例->>独立Test用例: Arrange：构造参数 + 设置Mock返回
    独立Test用例->>生产Service: Act：调用目标方法（单次动作）
    生产Service->>Mock边界Client: 依赖调用
    Mock边界Client-->>生产Service: 返回预设mock数据
    生产Service-->>独立Test用例: 返回结果、error
    独立Test用例->>独立Test用例: Assert：校验输出、error，只关心行为
    Note right of 独立Test用例: 不碰DB/第三方<br/>单条用例独立，互不影响<br/>内部实现调整，只要行为不变，测试稳定
```

## 四、Go正反示例（订单金额计算Service，贴近业务重构场景）

### ❌ 反面：腐化的单元测试（反模式）

```go
package service

import (
	"context"
	"database/sql"
	"testing"
)

// 坏测试：一个函数测N个场景，直接连真实DB，和实现细节绑定
func TestOrderCalc_Bad(t *testing.T) {
	// 混杂一堆Arrange，全局共用db
	db, _ := sql.Open("mysql", "real-dsn")
	defer db.Close()

	// 场景1
	svc := NewOrderService(db)
	res, err := svc.CalcAmount(context.Background(), 100, 0)
	if err != nil {
		t.Fatal(err)
	}
	if res.Total != 100 {
		t.Fatalf("want 100 got %d", res.Total)
	}

	// 场景2，继续复用同一个svc、db
	res2, err := svc.CalcAmount(context.Background(), 200, 0.1)
	if err != nil {
		t.Fatal(err)
	}
	if res2.Total != 180 {
		t.Fatalf("want 180 got %d", res2.Total)
	}

	// 场景3、4继续堆在这里……
}
```

问题清单：

1. 依赖真实数据库，速度慢，环境不稳定，CI容易随机失败
2. 多个测试场景挤在同一个Test函数，一个断言失败后面全部不执行
3. 夹具复用，测试之间互相污染状态，顺序不同结果不同（违反Independent）
4. 绑定存储细节，后续换存储引擎，整套测试全部失效

### ✅ 正面：整洁测试，子用例+AAA，mock依赖（Go标准table-driven风格）

先回顾生产代码（依赖抽象，承接上一章边界层思想）

```go
package service

import "context"

// AmountRepo 抽象接口，边界层，方便mock
type AmountRepo interface {
	GetDiscount(ctx context.Context, userID int64) (float64, error)
}

type OrderService struct {
	repo AmountRepo
}

func NewOrderService(r AmountRepo) *OrderService {
	return &OrderService{repo: r}
}

func (s *OrderService) CalcAmount(ctx context.Context, base int64, userID int64) (int64, error) {
	discount, err := s.repo.GetDiscount(ctx, userID)
	if err != nil {
		return 0, err
	}
	return int64(float64(base) * discount), nil
}
```

整洁测试（table-driven + subtest，Go社区推荐，严格AAA）

```go
package service

import (
	"context"
	"testing"
)

// MockRepo 轻量mock实现，只实现接口
type MockRepo struct {
	discount float64
	err      error
}

func (m *MockRepo) GetDiscount(_ context.Context, _ int64) (float64, error) {
	return m.discount, m.err
}

func TestOrderService_CalcAmount(t *testing.T) {
	tests := []struct {
		name    string
		repo    AmountRepo
		base    int64
		uid     int64
		want    int64
		wantErr bool
	}{
		{
			name: "无折扣，原价100",
			repo: &MockRepo{discount: 1.0},
			base: 100,
			uid:  1,
			want: 100,
		},
		{
			name: "9折，原价200",
			repo: &MockRepo{discount: 0.9},
			base: 200,
			uid:  2,
			want: 180,
		},
		{
			name: "折扣查询失败，返回错误",
			repo: &MockRepo{err: context.DeadlineExceeded},
			base: 100,
			uid:  3,
			wantErr: true,
		},
	}

	for _, tt := range tests {
		// subtest：每个用例独立，单独运行、单独报告
		t.Run(tt.name, func(t *testing.T) {
			// Arrange
			svc := NewOrderService(tt.repo)
			ctx := context.Background()

			// Act
			got, err := svc.CalcAmount(ctx, tt.base, tt.uid)

			// Assert
			if (err != nil) != tt.wantErr {
				t.Fatalf("err = %v, wantErr %v", err, tt.wantErr)
			}
			if !tt.wantErr && got != tt.want {
				t.Fatalf("got = %d, want %d", got, tt.want)
			}
		})
	}
}
```

优势：

1. 每个子测试独立，`go test -run="TestOrderService_CalcAmount/9折"` 单独跑单一场景
2. 无外部依赖，纯内存mock，速度极快（Fast）
3. 只校验**对外行为（返回值、error）**，内部实现调整，测试不用改
4. 结构统一AAA，任何人读测试一眼看懂：测什么、输入是什么、预期是什么

## 五、Mermaid流程图：单元测试 / 集成测试 分层边界

```mermaid
flowchart LR
    A[生产业务代码] --> B[单元测试]
    B --> B1[Mock所有外部依赖<br/>只验证业务逻辑行为<br/>快速、本地高频跑]
    A --> C[集成测试]
    C --> C1[真实DB/Redis/第三方服务<br/>验证边界契约、网络、序列化<br/>跑的慢，CI阶段执行]
    subgraph 原则
        P1[单元测试：越多越好，频繁跑]
        P2[集成测试：够用即可，不要泛滥]
    end
```

## 六、团队可直接落地Go测试规范（本章产出，可并入规范文档）

1. 单元测试遵循 AAA 范式，一个Act动作，一组相关断言；复杂场景拆分subtest，禁止一个测试堆大量无关断言。
2. 单元测试禁止直接依赖真实MySQL、Redis、HTTP第三方接口；外部依赖通过interface抽象 + mock隔离（承接第8章边界规范）。
3. 优先使用Go原生 `testing` + table-driven + t.Run子用例；mock优先轻量手写mock，按需使用mockgen，不要过度依赖重型mock框架。
4. 测试命名清晰：`Test{结构体}_{方法名}`；子用例name描述**业务场景**，不要描述实现细节。
5. 区分测试类型：单元测试放同包 `xxx_test.go`；集成测试可以单独放到 `test/integration/` 目录，单独标签 `//go:build integration`。
6. 不追求虚假覆盖率：不要为了覆盖率写和业务行为无关的测试；重构时，先保证测试稳定，再改生产代码。
7. 测试代码同样需要评审：测试也是代码，同样遵守命名、简洁、边界隔离的整洁代码规范，不允许“测试代码随便写”。
8. CI分层：先跑全部单元测试；单元全部通过后，再执行集成测试。

## 七、费曼自检问题

1. TDD三定律是什么？结合你日常Go开发，说说你觉得落地难点在哪？
2. FIRST原则分别是什么，哪一条最容易在团队中被破坏？举一个你见过的坏测试例子。
3. 为什么单元测试测**行为而不测实现**？如果测试绑定内部实现，重构的时候会发生什么？
4. AAA结构是什么，在Go table-driven测试里怎么对应上？
5. 单元测试和集成测试职责怎么划分？什么时候写单元、什么时候写集成？
