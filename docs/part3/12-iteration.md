# 第12章 迭代

> 承接前面章节节奏：核心主旨 + Mermaid时序/流程图 + Go正反示例 + 团队落地规范 + 费曼自检题

## 本章核心主旨
很多人误解：整洁代码是一次性写出来的。本章核心观点：**整洁代码来自持续迭代、持续重构，而不是初稿一步到位**。

- 项目不是“写完就结束”，软件是持续生长的；
- 迭代不等于随便堆功能，迭代需要守住整洁底线；
- 重构不是额外工作，是迭代周期内的固有环节；
- 风险控制：迭代要有测试防护，不能裸奔重构；
- 区分：新增功能、修复bug、重构代码，三者可以并行，但职责要清晰。

> 适配Go场景：Go项目经常长期维护、版本迭代、业务叠加，很容易在多轮迭代里慢慢腐化（结构体膨胀、函数越来越长、全局变量变多、err处理到处拷贝）。

## 一、核心概念拆解

1. **迭代的真相**
初稿必然粗糙。优秀代码的诞生链路：快速实现功能 → 测试覆盖 → 阅读、梳理、重构 → 再次验证 → 进入下一轮迭代。
不要追求第一次就写出完美代码，但是**不能放弃迭代打磨**。

2. **“持续重构” vs “大重构”**
- 小重构（日常迭代首选）：改命名、抽函数、合并重复逻辑、简化条件，每次改动范围小、容易评审、风险低；
- 大重构（尽量避免）：一次性推翻模块结构，改动量大，容易引入隐性bug、阻塞业务迭代；
书中倾向：**把重构分摊到每一轮迭代，拒绝“攒到后面一次性大改”**。

3. **迭代腐化的典型路径（重点）**
业务紧急 → 先加if/加分支快速上线 → 没有同步清理旧逻辑 → 下次迭代继续补分支 → 逻辑缠绕，没人敢动 → 技术债堆积

```mermaid
sequenceDiagram
    participant Dev as 开发
    participant Ticket as 需求工单
    participant Code as 代码仓库
    participant Test as 单元测试
    Dev->>Ticket: 接收迭代需求，工期紧张
    Dev->>Code: 直接在原有函数追加分支，快速实现
    Note over Dev,Code: 跳过重构，临时方案硬编码
    Dev->>Test: 只测新功能，原有逻辑不补用例
    Test-->>Dev: 测试通过，上线
    Ticket->>Dev: 下一轮新需求又来了
    Dev->>Code: 在已经臃肿的代码上继续叠加逻辑
    Note over Dev,Code: 代码腐化开始累积
    Dev->>Code: 不敢重构，担心牵一发而动全身
```

4. **健康迭代的标准时序（推荐团队流程）**

```mermaid
sequenceDiagram
    participant Dev as 开发
    participant PR as 代码评审
    participant Test as 单元/集成测试
    participant Code as 代码仓库
    Dev->>Code: 第一轮：实现基础功能，先跑通
    Dev->>Dev: 自我阅读代码，识别坏味道
    Dev->>Code: 小步重构：抽方法、重命名、消除重复
    Dev->>Test: 补充/更新测试用例，保障行为不变
    Dev->>PR: 提交PR，标注：新增功能 + 配套重构
    PR-->>Dev: 评审通过
    Code->>Dev: 合并完成，等待下一轮迭代优化
```

## 二、Go语言正反示例

### 反例：迭代不断叠加，不重构，函数持续膨胀
业务：订单状态判断，每迭代新增一种状态分支

```go
// bad：每次迭代直接追加if，函数越来越长，重复逻辑多
func CheckOrderStatus(status string, isPaid bool, isRefund bool) error {
    if status == "create" {
        return nil
    }
    if status == "paying" && !isPaid {
        return errors.New("等待支付")
    }
    // v1迭代新增
    if status == "paid" && isRefund {
        return errors.New("已退款")
    }
    // v2迭代新增
    if status == "closed" {
        return errors.New("订单已关闭")
    }
    // v3迭代继续追加if...长期下去无法维护
    return nil
}
```
问题：每一轮迭代只追加分支，不抽象；判断逻辑散落，相同条件重复写；后面新增状态极易写错。

### 正例：迭代中同步重构，抽离状态枚举+策略，方便后续迭代扩展

```go
// good：迭代时同步抽象，新增状态只需要扩展，不污染原有判断逻辑
package order

type OrderState string

const (
    StateCreate  OrderState = "create"
    StatePaying  OrderState = "paying"
    StatePaid    OrderState = "paid"
    StateClosed  OrderState = "closed"
)

type StateChecker func(isPaid, isRefund bool) error

var stateRuleMap = map[OrderState]StateChecker{
    StateCreate: func(_, _ bool) error { return nil },
    StatePaying: func(isPaid, _ bool) error {
        if !isPaid {
            return errors.New("等待支付")
        }
        return nil
    },
    StatePaid: func(_, isRefund bool) error {
        if isRefund {
            return errors.New("已退款")
        }
        return nil
    },
    StateClosed: func(_, _ bool) error {
        return errors.New("订单已关闭")
    },
}

func CheckOrderStatus(state OrderState, isPaid, isRefund bool) error {
    checker, ok := stateRuleMap[state]
    if !ok {
        return errors.New("未知订单状态")
    }
    return checker(isPaid, isRefund)
}
```
迭代收益：后续再来新状态，只需要往map注册一个checker，**不修改原有校验逻辑**，符合开闭原则；每次迭代新增能力，同时维持整洁。

> 重点提醒：不是一开始就要写成策略模式！初稿可以简单if；**迭代第二次、第三次碰到同类修改时，再重构抽象**，这就是本章提倡的节奏。

## 三、迭代重构的边界（哪些该在迭代里做，哪些不做）
✅ 适合迭代内小重构（随时做）

- 命名修正（变量、函数、结构体命名模糊）
- 提取重复代码为公共函数
- 简化嵌套if、消除深嵌套
- 拆分过长函数
- 调整注释，删除过时注释

❌ 不适合迭代内强行做（单独排迭代窗口）

- 整个模块数据模型推倒重设计
- 核心存储表结构大规模变更
- 跨多个服务的接口范式大改造

## 四、团队可直接落地规范（适配Go重构评审）

1. 迭代需求单，允许在同一个PR内包含【新功能代码 + 配套小重构】，重构部分单独标注；
2. 重构必须前置：有单元测试覆盖，重构前后业务行为不变；
3. 禁止：同一个迭代，一边重构底层核心逻辑，一边叠加复杂新业务；
4. 技术债登记：来不及在本轮迭代清理的坏味道，登记到工单，约定后续迭代偿还，不能直接遗忘；
5. 评审检查项：看迭代新增代码有没有“临时hack、硬编码、TODO不落地”，临时方案必须写明偿还时间。

## 五、费曼自检题（读完本章，尝试口头复述）

1. 为什么整洁代码靠迭代打磨，而不是一次写完美？
2. 小重构和大重构的区别，在Go项目维护里各自有什么风险？
3. 你现在日常迭代，有没有“先上线以后再改”最后再也没改的技术债？怎么把重构嵌入现有迭代流程？
4. 重构的时候，怎么保证迭代过程不会把原有业务搞坏？
