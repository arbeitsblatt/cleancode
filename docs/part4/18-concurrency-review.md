# 第18章 并发回顾

> 前置回顾：第13章【并发】、第17章【代码坏味道】；本章是并发思想复盘，聚焦**并发设计原则、并发坏味道、Go并发模型的陷阱与校验手段**。
> 原著以Java线程锁为主，本章全部转译适配Goroutine、channel、sync包、CSP模型，和你日常Go微服务、异步任务、协程池场景对齐。

## 一、本章主旨
误区：并发=开更多goroutine，用锁搞定竞争就完事。
本章核心论点：

1. 并发会改变代码的时间和执行顺序，**并发bug属于时序类bug，很难复现、很难单步调试**；它是一种特殊的代码坏味道来源。
2. 并发设计优先原则：**隔离可变状态**，而不是到处加锁保护状态。锁是兜底方案，不是首选方案。
3. 并发和业务逻辑解耦：并发策略（协程、限流、等待、取消）不应该侵入业务核心逻辑。
4. 并发代码同样遵守整洁代码规则：命名、单一职责、短函数、可测试。
5. 不要过早并发：先把同步逻辑写对、写干净，确认是性能瓶颈，再引入并发。

> Go适配重点：Go主打CSP（通信共享内存，而非共享内存通信），channel、context取消链、errgroup、sync原语是落地载体；同时识别Go里高频并发坏味道：泄露goroutine、忘记cancel、无边界协程、锁粒度太大。

## 二、Mermaid时序图：并发腐化链路 vs 整洁并发链路

```mermaid
sequenceDiagram
    participant Dev as 开发
    participant Gor as Goroutine
    participant State as 共享可变状态
    participant Test as 测试
    Note over Dev,Test: ❌ 腐化链路：随手开协程，无管控
    Dev->>Gor: go func(){}() 启动协程
    Gor->>State: 读写共享map，随手加锁
    loop 迭代叠加需求
        Gor-->>Gor: 新增分支，忘记处理退出条件
        Gor--x State: 锁粒度膨胀，竞争加剧
    end
    Test--x Dev: 偶现panic、数据错乱、goroutine泄露，很难复现

    Note over Dev,Test: ✅ 整洁并发链路：状态隔离 + 生命周期管控
    Dev->>State: 优先消除共享可变，用channel传递数据
    Dev->>Gor: context控制生命周期，有明确退出信号
    Gor->>Gor: 单一职责，只做一件异步任务
    Dev->>Test: 编写并发测试、race检测
    loop 迭代
        Gor-->>Gor: 边界可控，可优雅退出
    end
    Test-->>Dev: 稳定可复现，race工具可发现问题
```

## 三、核心概念拆解 + Go正反示例

### 3.1 并发第一准则：尽量不共享可变状态
CSP核心：**不要通过共享内存来通信；通过通信来共享内存**
❌ 反面：多goroutine无边界读写全局共享map，锁包裹一大段逻辑

```go
var dataMap = make(map[int64]string)
var mu sync.Mutex

func Set(k int64, v string) {
    mu.Lock()
    defer mu.Unlock()
    // 中间夹杂大量业务计算，锁持有时间很长
    time.Sleep(100 * time.Millisecond)
    dataMap[k] = v
}
```
问题：锁粒度粗、持有久，造成排队阻塞；锁范围容易随需求持续膨胀。

✅ 正面：channel串行接收，天然消除竞争，不需要锁

```go
func startWorker() chan<- pair {
    ch := make(chan pair, 8)
    go func() {
        m := make(map[int64]string)
        for item := range ch {
            m[item.k] = item.v
        }
    }()
    return ch
}
type pair struct {
    k int64
    v string
}
```
所有写入交给一个协程串行处理，从根源消灭数据竞争。

### 3.2 并发代码的生命周期管控（Go最高频坑）
所有goroutine必须有退出条件，不能无限后台跑，造成goroutine泄露。
✅ 标准方案：`context.Context` 传递取消、超时信号
❌ 反面：裸go协程，无法停止

```go
// 一旦启动，没有办法终止
go func() {
    for {
        fetchRemote()
    }
}()
```
✅ 正面：context管控生命周期

```go
func runTask(ctx context.Context) {
    for {
        select {
        case <-ctx.Done():
            return
        default:
            fetchRemote()
        }
    }
}
// 调用方：超时/取消自动退出
ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
defer cancel()
go runTask(ctx)
```

> 规范：对外暴露的异步函数，第一个参数优先为ctx。

### 3.3 区分：并发（Concurrency）和并行（Parallelism）

- 并发：逻辑上多个任务交错执行，在一个CPU核上也能跑，用于解耦任务、管理等待
- 并行：物理上同时执行，多核CPU同时跑多个任务
Go里goroutine是并发调度，不一定是并行；很多场景我们要的是并发解耦，而不是追求并行提速。

> 误区：看到IO等待就无脑开goroutine，不做限流，瞬间打爆下游。

### 3.4 并发的坏味道清单（Go项目CR重点）

1. **无边界goroutine**：循环里直接go func，没有协程池、没有计数，流量上来瞬间OOM
药方：使用worker池、带缓冲channel控制并发上限，errgroup管控一组任务

2. **忘记defer cancel()**：context生成后不执行cancel，造成资源泄露
药方：`ctx, cancel := xxx(); defer cancel()` 作为固定模板

3. **锁粒度过大**：锁包裹大量非竞争逻辑、IO调用
药方：缩小锁临界区，只保护状态读写，IO放到锁外面

4. **锁嵌套、多锁顺序不一致**：多个mutex，获取顺序随机，死锁风险
药方：固定加锁顺序，尽量减少多锁组合

5. **依赖goroutine执行顺序**：业务逻辑假设协程按启动顺序返回结果
药方：不要依赖调度时序，用channel传递结果、带上任务标识

6. **忽略race检测**：单元测试不开启 `-race`
药方：CI强制执行 `go test -race ./...`

### 3.5 并发测试原则
并发bug很难人工复现，**不要靠肉眼review完全保证安全**：

1. 自动化 + `go test -race` 是第一道防线，自动检测数据竞争
2. 并发测试要多次循环跑，增加触发时序异常概率
3. 并发逻辑尽量和业务逻辑拆分，异步调度单独封装

### 3.6 什么时候不适合并发

- 逻辑本身是强串行流程，依赖上一步结果
- 代码很简单，并发带来的复杂度收益为负
- 没有足够测试、没有race检测、没有压测手段

## 四、配套流程图：新增一段并发逻辑自检流程

```mermaid
flowchart LR
A[准备引入goroutine/并发] --> B{是否必须共享可变状态？}
B --否--> C[优先channel通信隔离状态]
B --是--> D[缩小锁临界区，固定加锁顺序]
C & D --> E{是否有退出/超时需求？}
E --是--> F[传入context，调用defer cancel]
E --否--> G[评估是否会泄露，设计退出信号]
F & G --> H{并发数量是否可控？}
H --否--> I[增加worker池、缓冲、上限控制]
H --是--> J[编写单元测试，开启-race检测]
I --> J
J --> K[压测，观察goroutine数量、锁竞争指标]
```

## 五、团队规范落地条款（Go规范可直接采纳）

1. 所有长时间运行goroutine，必须由context控制生命周期，禁止无法终止的裸协程
2. 循环内动态创建goroutine必须做上限管控，禁止无边界创建
3. context创建后必须配套defer cancel()，评审重点检查
4. 临界区只保留状态读写，IO、复杂计算移出锁范围
5. CI流水线强制开启 `-race` 竞争检测，竞争失败阻断MR合并
6. 优先CSP模型（channel）；sync.Mutex/atomic作为兜底方案，不优先使用
7. 并发调度逻辑和业务计算分离，异步框架单独包封装，业务层不感知协程细节

## 六、费曼自检题

1. 用大白话解释：并发和并行的区别，举一个Go场景例子
2. Go里面，goroutine泄露最常见的原因是什么，怎么预防？
3. 为什么共享可变状态是并发里的高风险点？CSP是怎么缓解这个问题的？
4. `-race` 能查出所有并发bug吗？它的能力边界是什么？

---

> 说明：原著到本章，正文章节全部结束。后面是附录。
> 读完本章，回复【继续】，开启附录部分：附录A 架构、附录B 单元测试、附录C 工具，同样保持这套详细格式+时序图、Go适配。
