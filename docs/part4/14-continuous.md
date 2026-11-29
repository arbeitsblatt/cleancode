# 第14章 持续

> **整洁不是一次性工作，是持续的习惯，学会在长期迭代里持续维护代码质量，而不是一次性写完美代码**

## 一、本章主旨

很多团队误区：写完上线就结束，后续需求叠加、补丁堆砌，代码快速腐化。
本章核心论点：

1. 不存在“写完就不用改”的完美代码；整洁是持续投入，不是一次性交付
2. 遵循童子军规则：**离开营地时，比进来的时候更干净**（Boy Scout Rule）
3. 小步重构优先，不要等专门的“重构大窗口”，大重构风险极高、很难落地
4. 区分：**功能开发** 和 **清理债务**，每次改动顺带清理一小块，积少成多
5. 代码债务不会自己消失；越拖，后续修改成本指数上升

> 适配Go场景：Go项目尤其容易出现债务——临时写的goroutine、未封装的sql、硬编码配置、废弃注释、重复helper函数，每次迭代顺手清理。

## 二、两种开发模式对比

```mermaid
sequenceDiagram
    participant Dev as 开发
    participant Code as 代码库
    participant PM as 产品/迭代
    Note over Dev,PM: ❌ 模式：攒着，集中大重构
    Dev->>Code: 新增需求，直接补丁
    Dev->>Code: 加if、复制粘贴逻辑
    loop 多个迭代
        Code-->>Code: 债务持续累积
    end
    Dev->>PM: 申请专门重构排期
    PM--x Dev: 业务优先，不批准
    Note over Code: 代码腐化，改一处崩多处

    Note over Dev,PM: ✅ 模式：童子军规则，每次改动顺带清理
    PM->>Dev: 本次需求
    Dev->>Code: 先修改实现需求
    Dev->>Code: 顺手清理接触到的模块（小重构）
    Code-->>Code: 局部整洁，债务缓慢收敛
    loop 每个迭代
        Dev->>Code: 接触哪里，擦亮哪里
    end
    Note over Code: 长期保持健康，无巨大重构卡点
```

## 三、核心概念拆解 + Go正反示例

### 3.1 童子军规则

> 原文：Always leave the code you’re editing a little better than you found it.

不是要求重写整个文件，**只优化你正在修改、阅读的那一小块**。

❌ 反面（只改需求，留下烂摊子）

```go
// 旧代码，到处硬编码，重复逻辑
func CalcOrderAmount(price float64, num int) float64 {
    // 2024临时写的，先不动
    return price * num * 0.95 // 固定折扣
}

// 新增需求：加运费，直接追加，不整理
func CalcOrderAmountWithFreight(price float64, num int, freight float64) float64 {
    return price * num * 0.95 + freight
}
```

问题：魔法数字重复、逻辑分散、两个函数耦合同一个折扣，后续改折扣要改两处，极易漏改。

✅ 正面（改动时顺带清理一小块，符合童子军规则）

```go
const DefaultDiscount = 0.95

// OrderBill 订单账单计算，单一职责
type OrderBill struct {
    Price   float64
    Count   int
    Freight float64
}

func (b *OrderBill) Amount() float64 {
    return b.Price * float64(b.Count) * DefaultDiscount + b.Freight
}
```

> 重点：不是停下需求花一整天重构，是**改这个功能的同时，顺手收拢**，改动范围小、评审容易、风险可控。

### 3.2 区分“审慎清理”和“盲目重写”

禁止：拿到一个模块，不分优先级，全量重写，引入大量回归bug。

- 删除废弃变量、废弃import、注释掉的死代码
- 给短命名、模糊命名重命名（userInfo → buyerInfo）
- 提取重复逻辑到独立函数
- 拆分超长函数
- 补充缺失error判断、简化嵌套if
- 对齐代码格式（gofmt/golangci-lint自动优先）

不推荐的动作（属于大重构，需要单独评审）

- 整个包的架构推翻重设计
- 数据库表结构、核心接口协议大规模变更
- 业务核心流程全部改写

### 3.3 技术债务的认知

债务 ≠ 烂代码，是**短期为交付做出的取舍**；债务本身没问题，问题是：没有持续偿还计划。

- 良性债务：有记录、计划偿还、范围小
- 恶性债务：遗忘、无限叠加、没人敢碰

Go工程落地：可以在TODO注释带上ticket/需求单号，而不是裸TODO

```go
// TODO(2026-11): 后续迭代重构，当前优先交付 | ticket:#1234
```

### 3.4 节奏：小而频繁，而不是大而稀少

大重构的天然缺陷：

1. 改动量大，CR很难审清楚
2. 业务并行迭代，极易大量冲突
3. 上线窗口期紧张，容易带病上线
4. 团队心理抗拒，产品不愿意给排期

小清理的优势：每次提交里混入少量整洁化改动，Git可以区分【业务变更】和【纯重构清理】（推荐：分开commit）

```
commit A: feat: 新增订单折扣上限逻辑 【业务】
commit B: refactor: 收拢订单金额计算，提取常量 【纯清理，无行为变更】
```

## 四、判断我这次能不能清理这段代码

```mermaid
flowchart LR
A[开始：我要改这段代码] --> B{我是否正在因为需求触碰它？}
B --否--> C[不要主动重构，不要碰]
B --是--> D{清理范围是不是很小？不改动对外行为}
D --否--> E[记录债务TODO，不本次清理，提单独任务]
D --是--> F[清理：命名、去重复、删死代码、简化分支]
F --> G[单测跑通，保证行为不变]
```

## 五、团队规范

1. 所有开发遵守童子军规则：**凡是本次需求修改触达的代码，顺手优化一小块**，不强求完美
2. 重构类提交必须和业务提交分开，refactor提交不能改变业务逻辑
3. 禁止无业务理由、无评估的全文件/全包重写
4. 技术债务统一登记，优先在后续迭代触达时偿还，不堆积
5. 静态检查（golangci-lint、gofmt）作为基础持续清理手段，CI卡点，自动化优先于人肉
6. 评审人有权拒绝只堆补丁、完全不做局部清理的MR
