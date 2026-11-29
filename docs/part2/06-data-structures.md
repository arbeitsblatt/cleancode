# 第6章 对象和数据结构

> 前置说明：本章核心矛盾——**对象 vs 数据结构**，很多Go开发写结构体分不清什么时候该封装行为、什么时候只是单纯承载数据；也是团队里容易写出“贫血模型、万能结构体、get/set泛滥”的重灾区。
> 核心一句话：**对象隐藏数据，暴露行为；数据结构暴露数据，没有（或者很少）行为。二者不要混在一起。**

## 一、原文核心要点拆解

### 1. 迪米特法则（本章最重要）

> 迪米特法则（最少知道原则）：模块不应该知道它操作对象的内部细节。
> 通俗版：**只和你的直接朋友说话，不要和朋友的朋友说话。**

违规句式（链式穿透，经典坏味道）：
`a.GetB().GetC().DoSomething()`
你不仅依赖B，还依赖C的结构；一旦B内部实现改动，整条链路全部崩掉。

✅ 正确做法：让`a`直接提供方法`a.DoCThing()`，内部封装对B、C的调用，外部看不见内部依赖。

> 重点区分：迪米特约束的是**对象**；如果你拿到的就是纯数据结构体（data structure），穿透字段是合理的，因为它本来就是用来暴露数据的。

### 2. 对象 vs 数据结构 对比表（Go视角）

| 项目 | 对象（Object） | 数据结构（Data Structure） |
| ---- | ---- | ---- |
| 核心 | 隐藏内部数据，对外暴露行为方法 | 直接暴露字段，几乎没有业务方法 |
| 访问 | 字段私有，通过方法交互 | 字段公开，直接读取赋值 |
| 目的 | 封装行为，符合OOP，灵活修改内部 | 承载数据，方便序列化、传输、DTO、PO |
| 扩展性 | 新增方法容易，新增数据难 | 新增字段容易，新增方法难 |
| Go典型例子 | service、domain领域模型（方法多，字段小写私有） | DTO、Req/Resp、数据库model、配置结构体 |

> 大坑：**不要搞“半对象半数据结构”**。结构体一半字段公开、一半私有，一堆get/set，又塞一堆业务方法。这是最脏的代码。
> Go没有class，靠结构体+方法实现，这个坑在Go项目里极其高发。

### 3. 数据、对象带来的扩展代价

- 如果你用**对象**：想新增一个行为，给对象加方法就行；想新增数据字段，所有已有方法、依赖都要改，代价大。
- 如果你用**数据结构**：想加字段，直接加；想新增一套业务逻辑，你要在外部到处写函数，散落在各个包，容易重复、不一致。

👉 架构取舍口诀：
业务逻辑复杂、需要隐藏内部状态 → 用对象（封装）
数据传输、数据库映射、简单载体 → 用数据结构（开放字段）

### 4. 不要无脑写 Getter / Setter
很多人惯性给所有结构体字段写Get/Set，把数据结构伪装成对象。

- 如果只是简单返回字段、赋值，没有校验、没有状态变更逻辑：**完全没必要写get/set**，直接开放字段，它就是数据结构。
- 只有赋值/取值时附带校验、联动修改其他字段、触发事件，才值得封装成方法。

## 二、Mermaid时序图1：迪米特法则 坏链路 vs 合规链路（自检可渲染）

```mermaid
sequenceDiagram
    participant 调用方
    participant UserService
    participant UserRepo
    participant DBModel
    Note over 调用方,DBModel: ❌ 违反迪米特：穿透多层，依赖内部细节
    调用方->>UserService: GetUser()
    UserService-->>调用方: return UserRepo实例
    调用方->>UserRepo: GetDBModel()
    UserRepo-->>调用方: return DBModel
    调用方->>DBModel: .Balance
    Note over 调用方,DBModel: ✅ 符合迪米特：只和直接朋友UserService交互
    调用方->>UserService: GetUserBalance(uid)
    UserService->>UserRepo: GetUser(uid)
    UserRepo->>DBModel: 查询数据
    UserService-->>调用方: 返回balance数值
```

## 三、Go正反示例

### 示例1：错误写法（混合形态 + 迪米特违规）

```go
package domain

// 半对象半数据结构，坏味道
type Wallet struct {
	Balance int64 // 公开字段
}

func (w *Wallet) GetBalance() int64 {
	return w.Balance
}

type User struct {
	wallet *Wallet // 私有
}

func (u *User) GetWallet() *Wallet {
	return u.wallet
}

// 调用方代码
// balance := user.GetWallet().GetBalance()  // 穿透！朋友的朋友，违反迪米特
```

### 示例2：重构后（对象，符合迪米特）

```go
package domain

// Wallet 领域对象：隐藏内部，提供行为
type Wallet struct {
	balance int64 // 私有，不对外暴露
}

func (w *Wallet) GetBalance() int64 {
	return w.balance
}

func (w *Wallet) Add(amount int64) error {
	if amount < 0 {
		return fmt.Errorf("amount invalid")
	}
	w.balance += amount
	return nil
}

type User struct {
	wallet *Wallet
}

// 对外直接提供能力，不暴露wallet给外部
func (u *User) GetWalletBalance() int64 {
	return u.wallet.GetBalance()
}

func (u *User) Recharge(amount int64) error {
	return u.wallet.Add(amount)
}
```
调用方只调用 `user.GetWalletBalance()`，完全不知道内部有Wallet结构体。

### 示例3：纯数据结构（DTO场景，允许直接访问字段）

```go
// UserDTO 只是传输数据，属于数据结构，没有业务行为
type UserDTO struct {
	UID     int64  `json:"uid"`
	Name    string `json:"name"`
	Balance int64  `json:"balance"`
}
// 这里直接 .Balance 完全合理，它本来就是数据载体
```

## 四、Mermaid流程图：结构体选型自检流程

```mermaid
flowchart TD
    A[新建Go结构体？] --> B{用途是什么？}
    B -->|数据库映射/HTTP入参出参/配置/简单载体| C[数据结构]
    C --> C1[字段公开，不写无意义get/set]
    B -->|领域模型、有状态、有业务行为、需要校验| D[对象（封装）]
    D --> D1[核心字段小写私有]
    D1 --> D2[只暴露业务方法，不暴露内部依赖]
    D2 --> D3[禁止返回内部成员对象让外部穿透]
```

## 五、团队可直接落地的规范条款（适配你Go重构/规范落地场景）

1. 代码评审检查：禁止多层链式穿透 `a.X().Y().Z()`，除非X/Y本身就是纯数据结构DTO；
2. 领域domain包下的模型优先走对象封装，不对外暴露内部子结构体；
3. DTO、Req、Resp、DB Model属于数据结构，允许直接访问字段，禁止无脑加空逻辑Get/Set；
4. 方法命名：不要叫GetXXX除非是简单取值；优先用业务语义，比如 `CanWithdraw()`、`Recharge()`；
5. 如果一个结构体70%都是get/set，没有复杂业务校验，说明它本质是数据结构，直接开放字段，删掉get/set。

## 六、费曼自检问题（读完本章用来输出自测）

1. 用自己的话讲清楚：对象和数据结构的区别，放到Go里对应什么场景？
2. 迪米特法则到底限制谁？拿到DTO的时候，能不能链式取字段？为什么？
3. 你在过往Go项目里，见过哪些“混合对象+数据结构”的坏代码？重构思路是什么？
4. 什么时候写Get方法是合理的，什么时候完全多余？
