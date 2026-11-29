# 第3章 函数

> 原书核心主旨：**函数是程序最小的行为单元；好函数只做一件事，简短、抽象层级一致、少入参、无副作用，清晰表达意图**

## 一、本章核心清单（先抓骨架）

1. 函数要**短**，并且越短越好
2. 函数只做**一件事**；一件事的判定标准：无法再拆出另一个同层级函数
3. 抽象层级统一：一个函数内部，不能高层逻辑、底层实现混在一起（不跨层）
4. 入参越少越好：0参 > 1参 > 2参；3个及以上参数强烈警惕
5. 避免输出参数（out参数）
6. 禁止副作用：函数承诺做A，偷偷额外修改外部变量/全局状态/DB，就是副作用
7. 优先使用异常，不要返回错误码（Go语境：优先error返回，拒绝全局错误标记）
8. 不要重复代码（DRY）
9. 命令/查询分离：要么修改状态，要么返回结果，不要同时做两件事

## 二、时序图1：坏函数执行链路（多层混杂、附带副作用

```mermaid
sequenceDiagram
    participant Caller as 调用方
    participant BadFunc as 糟糕的大函数(CalcUserRebate)
    participant DB as 用户DB
    participant Cache as Redis缓存
    participant Log as 日志组件
    Caller->>BadFunc: 传入userId, orderId, couponId
    BadFunc->>DB: 查询用户等级(底层SQL)
    BadFunc->>BadFunc: if判断等级，计算折扣(业务规则)
    BadFunc->>Cache: 更新用户最近下单时间【副作用】
    BadFunc->>BadFunc: 拼接rebate结构体
    BadFunc->>Log: 打印明细
    BadFunc-->>Caller: 返回返利金额
    Note over Caller,BadFunc: 问题：查询、计算、写缓存、打日志混在一起；调用方只想要返利，函数偷偷改缓存
```

## 三、时序图2：重构后，符合整洁原则的调用链路（单一职责、无隐藏副作用

```mermaid
sequenceDiagram
    participant Caller as 调用方
    participant GetUserLevel as getUserLevel(uid)
    participant CalcRebate as calcRebate(level,orderInfo)
    participant SaveLastOrder as saveLastOrderTime(uid)
    participant DB as 用户DB
    participant Cache as Redis缓存
    Caller->>GetUserLevel: userId
    GetUserLevel->>DB: 查询用户等级
    GetUserLevel-->>Caller: userLevel
    Caller->>CalcRebate: userLevel, orderInfo
    CalcRebate-->>Caller: rebateAmount
    Caller->>SaveLastOrder: userId
    SaveLastOrder->>Cache: 更新下单时间
    Note over Caller,SaveLastOrder: 职责拆分：查询等级 / 计算返利 / 更新缓存，各自只做一件事；副作用显式交给调用方控制
```

## 四、关键概念逐条拆解 + Go正反示例

### 4.1 短小、只做一件事

> 判定口诀：你能不能给这个函数起一个精准名字；如果里面能拆出另一个独立函数，说明它做多件事。

❌ 反面（Go，业务结算场景，团队里高频见到）

```go
// CalcSettlement 结算，里面混杂查询、校验、计算、写状态
func CalcSettlement(settleId string) error {
    // 查结算单
    s, err := db.GetSettle(settleId)
    if err != nil {
        return err
    }
    // 校验状态
    if s.Status != "pending" {
        return errors.New("status invalid")
    }
    // 算金额
    s.RealAmount = s.TotalAmount - s.Discount
    // 更新数据库
    return db.Update(s)
}
```

> 问题：查询、校验、计算、入库，4件事塞一个函数，单元测试难写、改一处容易影响别处

✅ 正面拆分

```go
// getSettleRecord 只负责查询
func getSettleRecord(settleId string) (*Settlement, error)
// validateSettlePending 只负责状态校验
func validateSettlePending(s *Settlement) error
// computeRealAmount 只负责金额计算（纯计算，无IO）
func computeRealAmount(s *Settlement) float64
// saveSettle 只负责持久化更新
func saveSettle(s *Settlement) error
```

### 4.2 抽象层级一致（最重要，CR高频卡点）

> 规则：函数里面所有语句，必须在**同一个抽象层次**
> 错误示范：函数开头是“结算”这种高层业务，中间直接裸写SQL字符串、redis.HGet这种底层调用

一句话理解：不要在“业务规则”里掺底层驱动调用。

### 4.3 参数列表：越少越好

- 0参数：最佳
- 1参数：常见（校验、转换）
- 2参数：可以接受（a和b天然配对，比如Compare(a,b)）
- ≥3参数：强烈怀疑职责过载；优先封装成结构体
❌ 反面

```go
func CreateOrder(uid int64, goodsId int64, num int, price float64, couponCode string, addrId int64) error
```
✅ 正面

```go
type CreateOrderReq struct {
    UserID     int64
    GoodsID    int64
    Num        int
    Price      float64
    CouponCode string
    AddrID     int64
}
func CreateOrder(req CreateOrderReq) error
```

> Go规范落地建议：所有接口、核心业务函数超过3入参，统一用Req结构体封装，写进团队规范

> 补充：输出参数（out参数）尽量避免

❌ 不推荐：`func GetUser(uid int64, out *User) error`
✅ 推荐：`func GetUser(uid int64) (*User, error)`

### 4.4 副作用：本章大坑，Go项目重灾区

> 定义：函数名字承诺A，暗地里修改外部变量、全局变量、缓存、DB、文件，这就是副作用。
> 例子：`CheckDiscount(userID)`，名字看起来只是查询校验，但内部偷偷修改了用户折扣计数。
> 危害：偶现bug、回归问题、单元测试不稳定，团队多人协作最容易踩。

两种处理方案：

1. 把副作用独立成单独函数，名字清晰体现会修改状态（`IncreaseDiscountCount`）
2. 纯计算函数做到**无状态、无IO、无外部依赖**，方便单测

### 4.5 命令查询分离（CQS原则）

> 规则：函数二选一
> - 查询（Query）：返回数据，**不修改任何状态**
> - 命令（Command）：修改状态，**不返回业务数据（可返回error）**

❌ 反例（同时查询+修改）

```go
// 名字歧义：到底是查询库存，还是扣减库存？
func CheckAndDeductStock(skuId string) (int, error)
```
✅ 拆分

```go
// Query：只查
func GetStock(skuId string) (int, error)
// Command：只扣减
func DeductStock(skuId string, num int) error
```

### 4.6 错误处理：用异常 / Go里用error，不要错误码
原书讲Java异常；Go适配解读：

- 不要用 `const SUCCESS = 0; const ERR_USER=1` 这种int错误码到处传递
- 优先返回 `(res, error)`；错误就是错误，不要把业务标识塞返回码
- 抽取错误包装、错误构造函数，避免重复写大量if err != nil

❌ 反面：古老风格

```go
const (
    CodeOK = 0
    CodeUserNotFound = 1001
)
func Login(name, pwd string) int
```
✅ Go标准整洁写法

```go
func Login(name, pwd string) (*UserSession, error)
```

### 4.7 不要重复代码 DRY
重复是所有坏味道的起点。Go重构里常见：相同的分页组装、相同的时间格式化、相同的DB查询前置校验，散落在各个handler里 → 抽公共函数/工具包。

## 五、流程图：函数整洁度自查流程（评审时直接拿来用）

```mermaid
flowchart TD
    A[拿到一个待评审/待重构函数] --> B{能不能一句话描述它做什么？}
    B -->|不能| C[函数做多件事 → 拆分]
    B -->|可以| D{内部语句抽象层级是否一致？}
    D -->|不一致| E[剥离底层逻辑，下沉到独立函数]
    D -->|一致| F{参数数量>3？}
    F -->|是| G[封装成结构体入参]
    F -->|否| H{有没有隐藏副作用？}
    H -->|有| I[副作用单独抽成Command函数，命名显式]
    H -->|无| J{是否同时修改状态+返回业务数据？}
    J -->|是| K[命令查询分离]
    J -->|否| L[函数基本整洁，继续检查命名、注释]
```

## 六、费曼自检题（读完本章，用来自测，你口述输出）

1. 怎么判断一个函数是不是“只做一件事”？用Go业务代码举一个你日常遇到的例子
2. 什么是副作用？在Go项目里，副作用会带来哪些调试、单测上的麻烦？你团队代码里有没有这类坑？
3. 命令查询分离（CQS）是什么，给一个结算/订单场景的正反对比
4. 函数参数变多的时候，Go里标准的整洁处理方案是什么？
5. 抽象层级混杂是什么现象？为什么高层业务代码里不能直接裸写redis/mysql底层调用？

## 七、落地到你们团队规范的可直接写入条款

> 你可以直接复制进Go编码规范文档：

1. 业务函数力求简短，一个函数只承担一项职责；可拆出独立函数则必须拆分
2. 函数内部保持抽象层级统一，禁止业务逻辑和底层驱动调用混杂
3. 入参超过3个，统一封装为xxxReq结构体；禁止大量位置入参
4. 区分Query/Command：查询类函数禁止修改外部状态；修改状态的函数命名必须体现变更动作
5. 禁止隐藏副作用；所有会修改DB、缓存、全局变量的函数，名字必须明示
6. 优先返回error，废弃数字错误码风格
