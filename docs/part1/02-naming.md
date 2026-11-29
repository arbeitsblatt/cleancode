# 第2章 有意义的命名

> 阅读方式：对照原书逐段阅读；Mermaid 图均可直接复制到 Typora / Obsidian / Mermaid Live Editor 渲染；本章核心：命名不是起名，是**传递意图、减少认知负载**。
> 前置提醒：第二章是全书落地性最强的章节之一，大量规则可以直接写入 Go 团队规范；Bob 大叔大量 Java 示例，全部转 Go 视角理解。
> 费曼主线：命名的本质是一种持续沟通；代码是写给人看的，编译器只是顺带执行。

---

## 前置总览流程图：好名字自检决策链（核心自检图）

```mermaid
flowchart TD
    A[准备命名：变量/函数/结构体/常量] --> B{名字是否暴露意图？<br/>看名字能不能直接看懂它是啥、干什么}
    B -->|否| BAD[坏名字：改名！不要靠注释解释名字]
    B -->|是| C{有没有误导性？<br/>不要用容易让人产生错误联想的词}
    C -->|是| BAD
    C -->|否| D{名字是否无歧义？<br/>避免相似名字混淆、数字后缀 a1/a2/data1}
    D -->|否| BAD
    D -->|是| E{名字匹配上下文（包/结构体/作用域）？<br/>短作用域短名字，全局/导出名字要完整}
    E -->|否| BAD
    E -->|是| F{是否符合业务术语、统一词汇表？<br/>团队一套词汇，不要同义混用：user/customer/member}
    F -->|否| BAD
    F -->|是| G{避免炫技缩写、生僻简写}
    G -->|否| BAD
    G -->|是| GOOD[合格命名 ✅]
```

## 时序图：阅读视角——读代码时，坏命名和好命名带来的认知时序差异

```mermaid
sequenceDiagram
    participant R as 阅读者（同事/未来的你）
    participant C as 代码

    Note over R,C: ❌ 坏命名认知链路（成本高）
    R->>C: 看到变量 data / tmp / info / a
    R-->>R: 不知道含义，开始读上下文代码
    R-->>R: 翻阅前后逻辑、查找赋值点
    R-->>R: 猜测含义，心里产生不确定感
    R-->>R: 不敢修改，害怕理解错引入bug

    Note over R,C: ✅ 好命名认知链路（低成本）
    R->>C: 看到变量 orderPayDeadline
    R-->>R: 直接获取意图：订单支付截止时间
    R->>C: 快速验证逻辑，不需要反复溯源
    R-->>R: 理解确定，有信心修改代码
```

## 时序图：团队词汇混乱带来的协作腐化时序（团队规范高频痛点）

```mermaid
sequenceDiagram
    participant D1 as 开发A
    participant D2 as 开发B
    participant D3 as 开发C
    participant Code as 项目代码库

    Note over D1,Code: 无统一词汇表的腐化过程
    D1->>Code: 新增结构体，使用术语 Customer（客户）
    D2->>Code: 同一种实体，新增接口，使用 User
    D3->>Code: 同一种实体，新增缓存key，使用 Member
    Note over D1,Code: 同一个业务实体，3个名字
    D1-->>D1: 阅读B代码，疑惑：User和Customer是不是同一个？
    D2-->>D2: 遇到Member，反复核对数据库确认实体
    D3->>Code: 新增if分支，做转换映射 customerId -> userId
    Code-->>Code: 出现大量转换胶水、注释说明“user即customer”
    Note over D1,Code: 认知成本持续上涨，极易产生逻辑bug
```

## 一、本章开篇核心论点

很多人以为命名就是起一个合法标识符，只要编译能过就行。
Bob大叔核心观点：

> 变量、函数、类的名字，应该回答所有关键问题：它为什么存在？它用来做什么？该怎么使用它？
> 如果名字需要注释来解释它本身，**这个名字就是失败的**。

✅ 阅读标记点：“如果名字需要注释，说明名字不好”段落
Go场景联想：

```go
// 用户id
var uid int64
```

问题：uid 本身是缩写，新人会疑惑：uid = userID？unionID？

> 不是不能缩写，是缩写必须在团队内达成强共识；优先写 userID。

❌ 典型反面：`var tmp int`、`var data []byte`、`func DoSomething()`
这类名字，没有传递任何意图。

## 二、本章逐条规则拆解 + Go正反示例（按原文顺序）

### 规则1：名字要揭示意图（最重要一条）

判断标准：看名字，不需要读实现，就能知道：用途、返回值含义、存放的数据是什么。
坏：

```go
var d int // 天数
var list []Order
func Handle(req *Request) error
```

好：

```go
var daysSinceExpire int
var pendingOrderList []Order
func CreateOrder(req *CreateOrderReq) error
```

> 原文重点：变量的生命周期越长，名字就要越详细。循环内临时迭代变量 `i` 没问题；全局导出变量不能叫 `i`。

### 规则2：避免误导

不要选用会欺骗读者的名字。

- 不要用 `accountList` 但它不是切片（Go里 `List` 容易让人认为是 slice）；如果是map，不要叫 xxxList
- 不要用相似名字制造混淆：`userInfo` / `userInfos`、`order` / `orderss`
- 布尔命名陷阱：
❌ `isNotValid`（负向命名，双重判断 `if !isNotValid` 很难读）
✅ `isValid`

Go示例：

```go
// ❌ 误导：名字叫 userList，实际是 map[int64]*User
var userList map[int64]*User

// ✅ 准确
var userMapByID map[int64]*User
```

### 规则3：做有意义的区分

不要靠数字后缀、无意义后缀区分名字：`a1,a2`、`info1,info2`、`userData,userInfo`。
原文例子：product、productInfo、productData，三者语义几乎无法区分。

> 区分必须是**业务语义上的区分**，不是文字上强行加后缀。

❌ 反面：

```go
var order1 *Order
var order2 *Order
```

✅ 正面：

```go
var paidOrder *Order
var unpaidOrder *Order
```

### 规则4：使用可读的名字

不要自创缩写、拼音、生僻简写，不要拼接无分隔小写串。
Go 采用驼峰命名（导出大驼峰、非导出小驼峰），天然支持可读性。
❌ `usrPrdExpDt`
✅ `userProductExpireDate`

> 思考：缩写只有行业通用、团队全员共识才允许，比如 ID、HTTP、URL。自己造缩写是坑。

### 规则5：使用可搜索的名字

单字母变量、魔法数字很难全局搜索。
循环里短作用域 `i,j` 是例外；**作用域大的变量绝对不能单字母**。
❌ `var t int`
✅ `var timeoutSec int`
在 Go IDE 全局搜索 timeoutSec 很容易定位；搜 t 会命中成千上万行。

### 规则6：避免编码（不要在名字里附加类型信息）

早年匈牙利命名法（strName、iAge）是本章明确反对的。

> Go 开发者高频踩坑：不要 `orderStruct`、`userMap`、`reqParam`
> 类型信息编译器和IDE可以hover看到，不需要塞在名字里。
> ❌ `orderStruct`
> ✅ `Order`

> 边界：如果同一个业务实体同时存在结构体、DTO、数据库模型，可以加语义后缀，不是类型后缀：OrderPO / OrderDTO，这是业务分层区分，不是匈牙利编码。

### 规则7：名字不要伤害心智映射（不要强行玩梗、自创隐喻）

不要用只有你懂的隐喻。比如用 `whale` 代表大订单，新人完全看不懂。
优先直白业务词汇，业务领域术语 > 隐喻。

### 规则8：每个概念对应一个词（统一词汇表！团队规范重中之重）

同一个业务对象，全项目统一一套单词：
比如用户：全程 User，不要一会 User、一会 Customer、一会 Member。
同一个动作：查询统一用 Query，不要 Query / Select / Get 随意混用。

> 这就是上面那张词汇腐化时序图对应的根源问题。
> 落地：团队维护一份【领域词汇表】，新增接口/结构体先查表。

### 规则9：不要双关（一词多义）

一个单词不要在不同地方代表完全不同的业务概念。
例如：`match`，一处代表订单匹配，另一处代表正则匹配，阅读者极易混淆。

### 规则10：使用解决方案领域名称 / 问题领域名称

- 通用技术组件：用计算机领域术语（Cache、Pool、Queue、Scheduler）
- 业务代码：优先业务领域术语（订单、分润、履约、核销）
不要在业务逻辑里乱用技术黑话，也不要在底层组件强行套业务名词。

### 规则11：添加有意义的上下文，不要冗余上下文

原文：单独 `state` 含义模糊；`orderState` 有上下文。
但是不要冗余：结构体 `Order` 内部字段，不需要 `orderState`，直接 `State` 即可。

```go
// ❌ 冗余
type Order struct {
    orderID int64
    orderState int
}
// ✅ 干净
type Order struct {
    ID int64
    State int
}
```

## 三、本章误区汇总表

| 误区 | 纠正 |
| --- | --- |
| 短名字更好，减少打字 | 打字成本极低；阅读、理解成本才昂贵。长作用域配长名字 |
| 缩写显得专业、简洁 | 只有通用公认缩写允许；自创缩写增加理解成本 |
| 名字加类型后缀更清晰 | 拒绝匈牙利命名；分层DTO/PO属于业务语义区分，不属于类型编码 |
| 相似变量加数字后缀区分 | 数字后缀是偷懒；应该用业务语义区分 |
| 注释弥补烂名字 | 注释是补充说明业务异常，不能用来解释名字本身 |

## 四、Go 综合反面/正面对照代码

```go
// ❌ 坏命名集合，集中体现本章所有问题
func DoIt(d int, o1 *Order, o2 *Order) error {
    var tmp int
    var data map[int]string
    if d > 10 {
        tmp = o1.Id
    } else {
        tmp = o2.Id
    }
    data["k1"] = fmt.Sprintf("%d", tmp)
    return nil
}
```

```go
// ✅ 重构后，遵循第二章命名原则
func FilterExpiredOrder(daysThreshold int, paidOrder *Order, refundOrder *Order) error {
    orderIDMap := make(map[int]string)
    if daysThreshold > ExpireDayLimit {
        orderIDMap["target"] = strconv.FormatInt(paidOrder.ID, 10)
    } else {
        orderIDMap["target"] = strconv.FormatInt(refundOrder.ID, 10)
    }
    return nil
}
```

## 五、阅读标记清单（看书标注）

1. “名字应当揭示意图”段落
2. 避免误导、有意义区分章节
3. 匈牙利命名法的批判段落
4. 每个概念一个词（统一词汇）
5. 名字上下文，避免冗余章节

---

## ✅ 读完第二章，费曼闭环3道问题

1. 大白话讲给Go新人：好名字的核心目标是什么？为什么注释救不了烂命名？
2. 结合咱们团队：同一个业务实体，大家随意混用 User / Customer / Member，会引发哪些连锁问题？（对照词汇腐化时序图）
3. Go里结构体内部字段、包外导出类型，在上下文和命名上，我们可以定一条什么可落地的规范？
