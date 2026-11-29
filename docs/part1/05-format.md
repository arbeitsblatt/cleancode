# 第5章 格式

> 原书核心主题：**代码格式关乎沟通。格式不是审美游戏，是团队低成本阅读、评审、维护的基础设施；格式的目标是让代码结构一眼可读，快速传递层次关系**

## 一、本章底层核心逻辑（第一性原理）
代码的首要读者是人，其次才是编译器。编译器不在乎换行、空行、缩进、间距；**人对视觉布局非常敏感**。
格式承担2个核心作用：

1. 垂直格式：用行数、空行、段落分组，表达【逻辑分组、依赖顺序、抽象层级】
2. 水平格式：行宽、缩进、空格、对齐，表达【从属关系、语句边界】

核心共识：

- 格式要有**一致性**，比“好不好看”优先级更高；团队统一一套规则，所有人遵守
- 格式服务于**局部可视性**：相关代码放近，无关代码隔开；高内聚在视觉上也要靠近
- 格式不能拯救烂逻辑，但糟糕格式会把本来还行的代码变得极难读懂、极易看错

> Go 天然自带 `gofmt` / `goimports`，这刚好是本章思想的工程落地：机器强制基础格式，人只需要关注**语义层面的排版、垂直组织**，而不是纠结逗号、空格对齐。很多团队会误以为：有gofmt就不用关心本章，这是误区。gofmt解决语法格式，**本章解决代码段落、文件结构、变量摆放、函数排布的阅读叙事逻辑**。

### 关键区分表（落地团队评审）

| 分类 | 核心原则 | 反模式 | Go落地手段 |
| ---- | ---- | ---- | ---- |
| 垂直密度 | 紧密相关的代码，视觉靠近；无关代码空行隔离 | 整个文件密密麻麻没有空行，或者到处乱插空行 | 一组变量、一组同职责函数之间空一行；不同模块块之间空两行 |
| 垂直顺序 | 自上而下叙事：先高层抽象，再细节；先调用者，后被调用（向下揭示） | 函数顺序乱跳，底层工具函数散在文件最上方，业务入口在末尾 | handler → service → 内部helper 从上到下排布 |
| 水平格式 | 行宽适度，不强行塞满整屏；缩进表达从属 | 超长单行链式调用、一堆参数挤在一行 | Go惯例 80~120字符，超过就换行；gofmt自动处理 |
| 变量位置 | 就近声明，用到之前才定义；局部变量紧贴使用处 | 所有变量一股脑全部堆在函数最顶部 | Go 短变量声明 `:=` 天然适合就近定义 |
| 依赖排布 | 导入分组、有序，标准库/第三方/内部包分开 | import乱序、混杂、不分组 | goimports自动分组排序，配合lint校验 |

## 二、Mermaid时序图1：【格式腐化的演进时序】

```mermaid
sequenceDiagram
    participant DevA as 开发A（初始编写）
    participant Code as 源码
    participant DevB as 迭代开发B
    participant DevC as 维护/排查问题C
    participant CR as 代码评审
    DevA->>Code: 初始代码，排版清爽、逻辑分组清晰
    Note over DevA,Code: 空行、顺序、分组有章法，阅读成本低
    DevB->>Code: 紧急改bug，随手粘贴代码，不调整排版
    DevB->>Code: 新增函数随便插在文件任意位置，不考虑叙事顺序
    DevB-->>CR: 评审只看逻辑对错，忽略格式混乱
    Note over DevB,CR: 团队无格式叙事约束，只依赖gofmt基础格式化
    DevC->>Code: 线上问题排查，滚动翻页寻找关联逻辑
    DevC->>DevC: 逻辑相关代码分散各处，视觉无边界
    DevC->>DevC: 看错变量归属、漏看分支，定位变慢、引入二次错误
```
解读时序：

1. 初始：排版良好，视觉和逻辑对齐
2. 迭代：紧急修改不维护垂直结构，CR只校验功能，放任结构腐化
3. 长期：文件变成代码垃圾堆，哪怕语法格式被gofmt修好，**逻辑叙事已经断裂**

## 三、Mermaid时序图2：【整洁格式开发流程】

```mermaid
sequenceDiagram
    participant Dev as Go开发
    participant Write as 编码
    participant FormatTool as gofmt/goimports
    participant SelfCheck as 自检垂直叙事
    participant Reviewer as CR评审人
    Dev->>Write: 编写业务代码
    Write->>FormatTool: 自动格式化（空格、缩进、import排序）
    FormatTool->>SelfCheck: 机器格式完成，进入人工排版校验
    SelfCheck-->>Dev: 自检3问：
    Note over SelfCheck,Dev: 1.相关代码是否靠近？2.阅读顺序自上而下通顺？3.变量是否就近声明？
    alt 结构混乱、分组错乱
        Dev->>Write: 调整函数顺序、增加/删除空行、拆分长块
    else 结构清晰
        SelfCheck->>Reviewer: 提交评审，格式叙事纳入评审检查项
    end
```

## 四、Go代码正反示例（贴合你的日常重构）

### ❌ 反面：垂直排版混乱，变量堆顶部、顺序颠倒

```go
package settle

import (
	"context"
	"errors"
	"fmt"
)

// 底层工具放最前面，业务入口在末尾；变量全部堆在函数头部
func calcTax(amount int64) int64 {
	return amount * 6 / 100
}

func SettleTrade(ctx context.Context, trade *Trade) error {
	var err error
	var tax int64
	var total int64
	var fee int64
	if trade == nil {
		return errors.New("trade nil")
	}
	fee = calcFee(trade)
	tax = calcTax(trade.Amount)
	total = trade.Amount + fee + tax
	err = saveSettleRecord(ctx, total, trade.ID)
	if err != nil {
		return err
	}
	return nil
}

func calcFee(t *Trade) int64 {
	return t.Amount * 2 / 100
}

func saveSettleRecord(ctx context.Context, total int64, tradeID string) error {
	// db save
	return nil
}
```
问题：

1. 底层 `calcTax` 跑到业务入口前面，阅读是倒叙；
2. 所有变量全部在函数顶部声明，阅读时需要来回记忆；
3. 没有空行做逻辑段落切分，一整块挤在一起。

### ✅ 正面：垂直顺序向下揭示、就近变量、段落空行隔离

```go
package settle

import (
	"context"
	"errors"
)

// SettleTrade 结算主入口（高层抽象放最上方）
func SettleTrade(ctx context.Context, trade *Trade) error {
	if trade == nil {
		return errors.New("trade nil")
	}

	fee := calcFee(trade)
	tax := calcTax(trade.Amount)
	total := trade.Amount + fee + tax

	return saveSettleRecord(ctx, total, trade.ID)
}

// calcFee 手续费计算（被主函数调用，紧跟主入口下方）
func calcFee(t *Trade) int64 {
	return t.Amount * 2 / 100
}

// calcTax 税费计算
func calcTax(amount int64) int64 {
	return amount * 6 / 100
}

// saveSettleRecord 持久化结算记录
func saveSettleRecord(ctx context.Context, total int64, tradeID string) error {
	// db save
	return nil
}
```
亮点：

1. 自上而下叙事：入口 → 依次调用的helper，向下揭示；
2. 变量就近 `:=` 声明，用完即走；
3. 用空行切分【参数校验、计算逻辑、持久化】三个逻辑段落；
4. gofmt负责空格缩进，人负责组织**阅读顺序和视觉分组**。

### ❌ 反面：水平超长行，阅读要横向滚动

```go
err := merchantRepo.UpdateMerchantConfig(ctx, merchantID, configName, configValue, enableFlag, startTime, endTime, operator, operatorUID, remark)
```

### ✅ 正面：换行拆分，从属关系清晰（gofmt友好）

```go
err := merchantRepo.UpdateMerchantConfig(
	ctx,
	merchantID,
	configName,
	configValue,
	enableFlag,
	startTime,
	endTime,
	operator,
	operatorUID,
	remark,
)
```

## 五、Mermaid流程图：格式CR检查清单（可直接放进评审模板

```mermaid
flowchart TD
    A[代码格式评审] --> B[机器格式化是否执行 gofmt/goimports？]
    B --否--> Z[先执行工具格式化再评审]
    B --是--> C[垂直叙事检查]
    C --> C1{高层入口是否在文件上方，被调用helper在后？}
    C1 --否--> C2[调整函数顺序，遵循向下揭示]
    C1 --是--> D{逻辑无关块有没有空行分隔？同组代码是否靠近？}
    D --否--> D1[增加/清理空行，分组对齐逻辑]
    D --是--> E{变量是否就近声明，不全部堆函数头部？}
    E --否--> E1[重构，改用 := 就近定义]
    E --是--> F[水平行宽检查]
    F --> F1{超长单行是否合理换行？}
    F1 --否--> F2[拆分参数/链式调用，控制行宽]
    F1 --是--> G[import分组：标准库｜第三方｜内部包]
    G --> H[格式评审通过]
```

## 六、可直接落地的团队规范条款（Go编码规范追加）

1. 基础格式强制交给机器：提交前必须执行 `gofmt -w` + `goimports`，CI卡点不通过禁止合并；人工不争论空格、tab、逗号对齐。
2. 垂直叙事规则：文件内遵循**向下揭示原则**，高层业务入口在前，它调用的私有helper依次在后；避免底层工具散在文件头部。
3. 空行规则：逻辑不同段落之间空一行；不同大模块之间可以空两行；禁止连续3行及以上空行。
4. 变量声明：Go优先使用短变量 `:=`，在使用位置附近声明；仅循环复用、提前判空场景使用 `var` 提前定义。
5. 行宽约定：代码行尽量控制在100字符以内，超过就换行；注释行同步遵守。
6. import 固定分组顺序：标准库包 → 外部第三方包 → 本团队内部包，goimports自动维持。
7. 格式一致性 > 个人审美偏好：哪怕个人不喜欢某种排布，以团队现存统一风格为准（当修改旧文件时，跟随原有文件风格）。
8. 重构清单：每次修改文件，顺带维护文件内函数顺序、段落分组；不允许随便插入函数破坏阅读流。

## 七、费曼自检题

1. gofmt已经能自动格式化代码，为什么本章依然重要？机器做不到什么？
2. 解释“向下揭示原则”，举一个你业务代码里适合这样排布的文件结构。
3. 变量就近声明的好处是什么？什么场景下，Go里面适合把变量提前在函数顶部定义？
4. 格式一致性的优先级高于“看起来更好看”，你在CR遇到和自己审美不一样但符合团队规范的代码，怎么处理？
5. 一个文件函数很多、不断追加，慢慢变成上下跳转才能看懂，这属于格式腐化还是设计腐化？边界在哪里？
