# 第10章 类

> 原书核心主旨：虽然本书以Java面向对象为基础写类，但Go没有class、没有继承，靠**结构体+方法、嵌入、接口**实现封装、内聚、解耦。本章核心：高内聚、低耦合、封装、职责单一、拒绝胖类、继承的陷阱、优先组合。我们把Java类的原则翻译成Go工程实践。

## 一、本章核心要点清单

1. **类的第一原则：单一职责原则 SRP（Single Responsibility Principle）**
一个类（Go里对应一个结构体）只应该有一个修改理由，只负责一件事。

    - 职责 = 变更原因；有N种变更原因 = 职责N重
    - 胖类（God Class）：什么都往里塞，配置、DB读写、业务计算、推送、日志全在一个struct里，改一处多处受影响、测试困难。
2. **内聚（Cohesion）**
高内聚：结构体的字段，被它的大多数方法共同使用；方法围绕同一组数据操作。
低内聚：一堆无关字段堆在一起，A方法只用字段a，B方法只用字段b，互相几乎不搭边 → 应该拆成多个struct。

> 原书：保持内聚性，并且维持它。内聚丢失，就是类腐化的起点。

3. **封装：隐藏内部数据，暴露行为**

    - Go依靠大小写实现访问控制：小写私有、大写导出
    - 坏做法：直接导出结构体字段，外部随意读写；字段约束、校验逻辑散落在调用方
    - 好做法：字段私有，通过方法（Get/Action）访问、修改，校验、规则收敛在struct内部
4. **继承 vs 组合（本章重点，Go高频踩坑）**
Java大量用继承，**Go禁止继承，提倡嵌入（embedding），本质是组合语法糖**

    - 继承：is-a；强耦合，父类改动，所有子类连锁影响，脆弱基类问题（原书强烈警示）
    - 组合：has-a；把依赖作为结构体成员，或者嵌入其他struct；灵活、可替换、可mock
    - 嵌入误区：不要滥用嵌入模拟继承；嵌入不是继承，只是方法提升。
5. **类应该短小，而不是巨大；方法也短小（呼应第3章函数）**
类短小 ≠ 字段少，而是**变更理由少、职责单一**。

6. **依赖倒置原则 DIP（本章重点，衔接前面边界、单元测试）**
依赖抽象（interface），不要依赖具体实现。高层业务struct不依赖底层存储、SDK，依赖抽象接口。
正好承接第8章边界隔离、第9章单元测试mock的设计思想。

7. **类腐化过程（时序图对应这个链条）**
一开始职责清晰 → 需求迭代，随手新增方法、字段 → 职责变多，内聚下降 → 字段到处被读写，封装破坏 → 胖类诞生，改代码心惊胆战，测试复杂，bug丛生。

## 二、Mermaid时序图：胖类（低内聚、职责混杂）腐化调用链路

```mermaid
sequenceDiagram
    participant 业务Handler
    participant 胖订单结构体OrderGod
    participant MySQL
    participant Redis
    participant 推送SDK
    Note over 业务Handler,推送SDK: 坏：一个struct包揽查询、计算、存储、缓存、消息推送
    业务Handler->>OrderGod: CalcAmount()
    OrderGod->>OrderGod: 金额计算逻辑
    业务Handler->>OrderGod: Save()
    OrderGod->>MySQL: INSERT订单
    业务Handler->>OrderGod: CacheSet()
    OrderGod->>Redis: 写入缓存
    业务Handler->>OrderGod: SendNotify()
    OrderGod->>推送SDK: 调用推送
    Note right of OrderGod: 修改推送逻辑，有可能影响金额计算<br/>所有功能耦合在一起，无法单独mock一部分
```

## 三、Mermaid时序图：拆分后、高内聚、职责分离的整洁结构体链路

```mermaid
sequenceDiagram
    participant 业务Handler
    participant Svc as OrderService（业务计算，单一职责）
    participant Repo as OrderRepo（存储层，DB读写）
    participant Cache as OrderCache（缓存层）
    participant Notify as NotifyClient（推送边界客户端）
    participant MySQL
    participant Redis
    participant 推送SDK
    Note over 业务Handler,推送SDK: 好：每个struct只做一件事，依赖抽象
    业务Handler->>Svc: CalcAmount()
    Svc->>Repo: 查询基础订单数据
    Svc->>Cache: 读取优惠缓存
    业务Handler->>Repo: Save()
    Repo->>MySQL: 持久化
    业务Handler->>Cache: Set()
    Cache->>Redis: 写入缓存
    业务Handler->>Notify: Send()
    Notify->>推送SDK: 推送
    Note right of Svc: 修改推送逻辑完全不碰Svc<br/>每个组件可独立测试、替换
```

## 四、Go正反示例（订单场景）

### ❌ 反面：上帝胖结构体，低内聚、破坏封装、职责泛滥

```go
package order

import (
	"context"
	"db"
	"rediscli"
	"notify-sdk"
)

// 胖类：一个结构体什么都干
type OrderGod struct {
	DB     *db.Client
	Redis  *rediscli.Client
	Notify *notify-sdk.Client
	// 订单数据直接导出，外部可以随便改
	ID      int64
	UserID  int64
	Amount  int64
	Status  string
}

// 金额计算
func (o *OrderGod) CalcAmount() int64 {
	return o.Amount
}

// 落库
func (o *OrderGod) Save(ctx context.Context) error {
	return o.DB.Save(ctx, o)
}

// 写缓存
func (o *OrderGod) CachePut(ctx context.Context) error {
	return o.Redis.Set(ctx, o.ID, o)
}

// 推送通知
func (o *OrderGod) SendNotify(ctx context.Context) error {
	return o.Notify.Send(ctx, o.UserID, "订单已创建")
}
```

问题清单：

1. 职责爆炸：业务计算、持久化、缓存、推送全部塞在同一个struct，**多个变更理由**，违反SRP
2. 字段全部导出，外部可以直接修改 `o.Status = "xxx"`，没有校验，封装失效
3. 耦合全部具体实现：DB、Redis、SDK都是具体类型，无法单独mock一部分逻辑
4. 内聚极低：新增推送渠道、换数据库，都要修改这个结构体，牵一发动全身
5. 单元测试必须同时准备DB、Redis、推送SDK，测试笨重，极易不稳定

### ✅ 正面：拆分，高内聚、私有字段、依赖抽象、单一职责

第一步：分层拆分，定义接口（DIP）

```go
package order

import "context"

// 领域模型：只承载订单数据，字段小写私有，提供方法控制修改
type Order struct {
	id     int64
	userID int64
	amount int64
	status string
}

// 构造函数，强制校验，不允许外部直接new
func NewOrder(uid int64, amount int64) (*Order, error) {
	if amount <= 0 {
		return nil, errors.New("amount invalid")
	}
	return &Order{
		userID: uid,
		amount: amount,
		status: "pending",
	}, nil
}

// 只读方法，控制对外暴露，不直接导出字段
func (o *Order) ID() int64     { return o.id }
func (o *Order) Amount() int64 { return o.amount }
func (o *Order) Status() string { return o.status }
func (o *Order) SetPaid() {
	o.status = "paid"
}

// Repo抽象：存储职责，只定义读写
type OrderRepo interface {
	Save(ctx context.Context, ord *Order) error
	GetByID(ctx context.Context, id int64) (*Order, error)
}

// Notify抽象：推送职责
type NotifyClient interface {
	Send(ctx context.Context, uid int64, msg string) error
}

// OrderService：【单一职责】订单业务逻辑计算，只依赖抽象
type OrderService struct {
	repo   OrderRepo
	notify NotifyClient
}

func NewOrderService(r OrderRepo, n NotifyClient) *OrderService {
	return &OrderService{repo: r, notify: n}
}

func (s *OrderService) CreateOrder(ctx context.Context, uid int64, amount int64) (*Order, error) {
	ord, err := NewOrder(uid, amount)
	if err != nil {
		return nil, err
	}
	err = s.repo.Save(ctx, ord)
	if err != nil {
		return nil, err
	}
	_ = s.notify.Send(ctx, uid, "订单创建成功")
	return ord, nil
}
```

优势：

1. Order领域结构体：只持有订单数据，状态变更收敛在内部方法，封装完整，外部不能乱改字段
2. OrderService：只负责订单业务编排，**变更理由只有“订单业务规则变化”**，满足SRP
3. 存储、推送都是接口抽象，可以独立mock（承接第9章单元测试）
4. 想换推送渠道，只新增NotifyClient实现，不动OrderService；想换存储，新增Repo实现
5. 内聚清晰，每个结构体的方法只围绕自己职责内的数据操作

> 补充Go嵌入的正确与错误示例（对应原书继承陷阱）
> ❌ 错误：嵌入来模拟继承
> ```
> type BaseRepo struct { db *db.Client }
> type OrderRepo struct { BaseRepo } // 误以为是继承，强耦合基类
> ```
> ✅ 正确：嵌入只是复用方法，依然是组合；优先作为成员，而不是无脑嵌入
> ```
> type OrderRepo struct {
> 	base *BaseRepo
> }
> ```

## 五、Mermaid流程图：类（结构体）设计判定流程

```mermaid
flowchart TD
    A[新增一个struct] --> B{是否只有一个变更理由?}
    B -- 否 --> C[拆分成多个独立struct，各自单一职责]
    B -- 是 --> D{字段是否小写私有?}
    D -- 否 --> E[改成私有，通过方法读写、增加校验]
    D -- 是 --> F{依赖是interface还是具体实现?}
    F -- 具体实现 --> G[抽取抽象接口，依赖倒置]
    F -- interface --> H[合格，高内聚整洁结构体]
```

## 六、团队可直接落地Go结构体（类）规范（本章产出，并入团队规范）

1. 遵循SRP：一个struct只承担一类职责，只有一类变更原因；禁止上帝胖struct。业务、存储、缓存、消息推送必须拆分开。
2. 优先封装：领域模型的内部字段默认小写私有；通过构造函数、方法读写状态，业务校验收敛在方法内部，禁止到处直接赋值导出字段。
3. 优先组合，谨慎嵌入：嵌入是方法提升，不是继承；不要用嵌入实现“is-a”关系；is-a优先用interface描述行为。
4. 高层业务struct依赖interface，不直接依赖DB、Redis、SDK具体客户端（DIP，联动第8、9章）。
5. 结构体配套构造函数 `NewXxx`：复杂对象禁止裸 `&Xxx{}` 到处初始化，构造函数集中做参数校验。
6. 控制大小：如果一个struct的方法、字段持续膨胀，先评估拆分，而不是继续往里追加逻辑。
7. 内聚检查：审视每个方法，看它用到多少本struct字段；大量方法只使用少量孤立字段，就是低内聚信号，需要拆分。
8. 区分领域模型、服务、仓库：

    - Model：承载数据、状态行为
    - Service：业务编排、规则
    - Repo/Client：边界、存储、外部调用

## 七、费曼自检问题

1. 单一职责原则SRP到底是什么？在Go里，怎么判断一个struct违反SRP？举一个你见过的胖结构体例子。
2. Go没有类和继承，怎么实现封装？导出字段的危害是什么？
3. Go嵌入（embedding）和继承的区别是什么？什么时候不该用嵌入？
4. 依赖倒置DIP在这个章节怎么和SRP配合？对单元测试带来什么好处？
5. 一个struct内聚丢失的典型信号有哪些？你的重构步骤是什么？
