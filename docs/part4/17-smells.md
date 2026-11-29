# 第17章 味道与启发

> 前置回顾：16章 小步重构；本章是全书的**坏味道速查手册**，核心：坏味道是信号，不是bug；它提醒你这里需要重构，本身不一定会直接报错。先识别味道，再选择对应的重构手段修复。

## 一、本章主旨
很多误区：代码能跑=没问题。
本章核心论点：

1. 代码坏味道，是肉眼可识别的“设计异味”，是潜在隐患的预警，不是缺陷
2. 不要教条：不是看到一个味道就必须立刻重构，要权衡场景、成本、测试覆盖
3. 每个坏味道对应一套标准的重构药方，和上一章小步重构配合使用
4. Go没有继承、类多态，很多面向对象的坏味道会变形，要按Go的思维识别（结构体、接口、包、函数）
5. 干净代码是持续嗅探、持续消除异味的过程，一次消灭所有味道不现实

> Go适配重点：过滤原著Java OOP专属味道（继承相关、this、子类重载等），重点保留并翻译对Go工程有效的条目，结合日常CR场景。

## 二、Mermaid时序图：坏味道的腐化链路

```mermaid
sequenceDiagram
    participant Dev as 开发
    participant Code as 代码
    participant Req as 新需求
    Note over Dev,Req: 坏味道累积链路
    Dev->>Code: 临时补丁，留下轻微坏味道（长函数/魔法数字）
    Req->>Dev: 新增需求
    Dev->>Code: 在有味道的代码上继续叠加if、复制逻辑
    loop 多轮迭代
        Code-->>Code: 味道叠加，耦合加深
    end
    Dev->>Code: 尝试改逻辑，牵一发动全身
    Dev--x Dev: 改bug困难、容易引入回归

    Note over Dev,Req: 嗅探修复链路
    Dev->>Code: 阅读代码，识别坏味道信号
    Dev->>Code: 小步重构（有测试保护）
    Code-->>Code: 消除该异味，结构变清晰
    Req->>Dev: 后续需求改动成本降低
```

## 三、核心概念拆解 + Go正反示例（重点坏味道清单+药方）

### 1. 神秘命名（Mysterious Name）
信号：名字表意模糊，猜半天才能知道变量/函数干什么
❌ 反面

```go
func DoIt(p *Param) error {
    // 谁知道DoIt是干嘛？p是什么参数？
}
```
✅ 正面

```go
func CalcSettlementBill(param *SettlementParam) error {
}
```
药方：重命名；命名要回答：它做什么、属于什么领域。

### 2. 重复代码（Duplicated Code）【最高优先级味道】
信号：相同/近似逻辑复制粘贴多份，改一处漏一处
❌ 反面：两处订单金额计算逻辑
✅ 药方：抽取公共函数/方法；提取常量；封装helper包

### 3. 长函数（Long Function）
信号：一眼看不完，一堆变量、多层if嵌套
判断标尺：**函数做一件事**，大部分函数控制在10–20行内（Go实践）
药方：抽取函数、提前return消除嵌套、拆分职责

### 4. 长参数列表（Long Parameter List）
信号：一个函数传入5个以上零散入参
❌ 反面

```go
func CreateOrder(uid int64, goodsId int64, num int, price float64, freight float64, discount float64) error
```
✅ 正面：打包为结构体

```go
type CreateOrderReq struct {
    UID      int64
    GoodsID  int64
    Num      int
    Price    float64
    Freight  float64
    Discount float64
}
func CreateOrder(req CreateOrderReq) error
```
药方：参数聚合为结构体；从结构体读取依赖，减少传参

### 5. 全局数据（Global Data）
信号：全局var、全局map，到处读写，状态不可控，并发场景极易踩坑
❌ 反面

```go
var UserCache = make(map[int64]*User)
```
✅ 正面：封装成结构体，通过方法访问，加锁、控制读写

```go
type UserCache struct {
    mu sync.RWMutex
    m  map[int64]*User
}
func (c *UserCache) Get(uid int64) (*User, bool) {
    c.mu.RLock()
    defer c.mu.RUnlock()
    u, ok := c.m[uid]
    return u, ok
}
```
药方：封装状态、限制访问；优先依赖注入代替全局变量

### 6. 魔鬼数字/魔法值（Magic Number）
信号：代码里裸写 0.95、86400、2000，不知道含义
药方：定义具名常量

### 7. 依赖痴迷（Dependent Function）
信号：函数A大量读取结构体B内部字段，B的内部细节到处泄露
Go里典型：跨包直接访问导出字段，大量`.Field`链式读取
药方：给结构体增加方法，把字段访问收敛到类型内部（迪米特法则）

### 8. 布尔参数（Flag Argument）
信号：入参传bool，同一个函数两套逻辑分支，调用方看不懂true/false含义
❌ 反面

```go
func ListOrder(uid int64, withDeleted bool) ([]Order, error)
```
调用：`ListOrder(1001, true)`，true是什么？
✅ 正面：拆成两个函数

```go
func ListOrder(uid int64) ([]Order, error)
func ListOrderWithDeleted(uid int64) ([]Order, error)
```
药方：拆分函数；或者定义枚举类型代替bool

### 9. 注释过多（Don’t Comment Bad Code）
信号：用大段注释去解释烂代码，注释在为糟糕的设计擦屁股

> 记住：好代码尽量自解释；注释用来解释**为什么**，不是解释做了什么

药方：优先重构代码让它可读，而不是堆注释

### 10. 死代码（Dead Code）
信号：不再调用的函数、变量、分支、注释掉的代码块
Go识别：IDE灰色标识、golangci-lint `unused` 检查
药方：直接删除；要恢复去git历史找，不要留在代码里

### 原著里Go几乎碰不到、可以忽略的味道
类继承相关：狒狒继承、临时字段、子类冗余、向下转型等，Go无继承，跳过。

## 四、配套流程图：坏味道识别&处理决策树

```mermaid
flowchart LR
A[嗅探到一段代码有坏味道] --> B{这个味道是否会持续放大风险？}
B --否，单次临时脚本/一次性工具--> C[标记TODO，不重构]
B --是，业务核心、频繁修改--> D{是否有单元测试覆盖？}
D --否--> E[先补测试]
D --是--> F[选择单一重构动作，小步改动]
E --> F
F --> G[跑完测试，验证行为不变]
G --> H[提交 refactor commit]
```

## 五、团队规范落地条款（Go CR 可用）

1. CR评审优先嗅探坏味道，不止看功能是否正确
2. 禁止用注释掩盖代码坏味道；看不懂优先重构，而不是加注释
3. 全局可变状态属于高风险味道，新增代码尽量避免
4. 长参数列表一律优先聚合为请求结构体
5. 死代码、未使用导入、废弃常量，发现即清理（童子军规则）
6. 坏味道不等于必须本次修复：紧急bug、临近上线，可登记债务TODO，后续迭代触碰时处理
7. golangci-lint配置：开启unused、goconst、funlen，自动化拦截一部分味道

## 六、费曼自检题

1. 坏味道是不是bug？一句话区分
2. 布尔参数为什么是坏味道？Go里面怎么改造？
3. 重复代码为什么是所有味道里优先级最高的？
4. 遇到一段有味道但没有测试覆盖的核心代码，你的处理顺序是什么？
