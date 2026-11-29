# 第13章 并发

## 本章核心主旨
并发不是用来提速的简单工具，**并发会显著提升代码复杂度**。很多bug不是业务逻辑错了，是时序、共享资源、可见性、竞态带来的隐性问题。
本书核心观点：

1. 并发和解耦是两件事，并发是一种独立设计维度；
2. 共享可变状态是万恶之源；
3. 并发代码很难调试，时序bug很难复现，必须提前设计、测试；
4. 不要随手开线程/协程；并发要有边界、生命周期、关闭信号；
5. 并发方案优先隔离数据，其次才是加锁。

> Go天然主打CSP、goroutine、channel，和本书传统线程锁思路既有重合，也有取舍。本章重点把书中思想映射到Go协程模型，避免大家直接把Java锁思维照搬进Go。

## 一、核心概念拆解

1. **并发的本质：独立执行流交错调度**
并发 ≠ 并行。

- 并发：多个任务交替使用同一个CPU核，逻辑上同时推进；
- 并行：多个任务在多个CPU核上真正同时运行。
Go里goroutine是用户态轻量执行单元，由runtime调度，这也是为什么Go很容易写出并发代码，但也更容易写出失控并发。

2. **核心痛点：竞态条件（Race Condition）**
多个执行流**同时读写同一份可变共享数据**，最终结果取决于调度时序，结果不稳定，偶现bug，复现极难。
书中原则：**尽量不共享可变数据；必须共享时，严格保护访问**。

3. **两种并发范式（书中）**
- 守卫共享数据：锁（mutex）保护临界区；
- 复制/隔离数据：每个执行流持有自己的数据，不共享；
Go额外补充：CSP，通过channel通信代替共享内存。

> Go谚语：**不要通过共享内存来通信；而要通过通信来共享内存**，和本章思想高度契合。

4. **并发腐化时序图（坏实践流程）**

```mermaid
sequenceDiagram
    participant Main as 主协程
    participant G1 as goroutine 1
    participant G2 as goroutine 2
    participant Data as 共享变量 count
    Main->>G1: go func() { count++ }()
    Main->>G2: go func() { count++ }()
    Note over G1,G2: 无锁、无channel、无同步
    G1->>Data: 读取count
    G2->>Data: 读取count
    G1->>Data: 计算+1，写回
    G2->>Data: 计算+1，写回
    Note over Data: 两次自增，只生效一次，数据丢失
```

5. **健康的并发控制时序（推荐）**

```mermaid
sequenceDiagram
    participant Main as 主协程
    participant Worker as 工作协程
    participant Ch as channel / sync.Mutex
    Main->>Worker: 启动worker，传入ctx用于停止信号
    loop 任务循环
        Worker->>Ch: 请求任务 / 发送结果
        Ch-->>Worker: 返回任务数据
        Worker->>Worker: 本地处理，使用私有数据
    end
    Main->>Ch: 关闭通道 / ctx cancel
    Ch-->>Worker: 收到退出信号
    Worker->>Worker: 清理资源、退出，不泄露goroutine
```

## 二、Go语言正反示例

### 反例：裸goroutine + 共享可变变量，竞态风险

```go
package main

import (
	"fmt"
	"time"
)

func main() {
	count := 0
	for i := 0; i < 1000; i++ {
		go func() {
			count++ // 读写共享变量，无同步，race
		}()
	}
	time.Sleep(100 * time.Millisecond)
	fmt.Println(count)
}
```
问题：

- 没有同步保护，存在数据竞争；
- 结果每次运行不一样；
- goroutine没有统一关闭控制；
- 无法等待全部协程执行完成（sleep是野路子，不可靠）。
检测方式：`go run -race main.go` 直接报data race。

### 方案A：sync.Mutex 保护临界区（书中“守卫数据”方案）

```go
package main

import (
	"fmt"
	"sync"
)

func main() {
	var wg sync.WaitGroup
	var mu sync.Mutex
	count := 0

	for i := 0; i < 1000; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			mu.Lock()
			count++
			mu.Unlock()
		}()
	}
	wg.Wait()
	fmt.Println(count)
}
```
适合场景：少量共享状态、读写简单。
缺点：锁粒度如果控制不好，容易串行、死锁、性能瓶颈。

### 方案B：Channel 通信，Go CSP风格（优先推荐，契合Go设计哲学）

```go
package main

import (
	"fmt"
)

func main() {
	taskCh := make(chan struct{}, 1000)
	resultCh := make(chan int)

	// 聚合协程，单独维护计数，count不再共享
	go func() {
		count := 0
		for range taskCh {
			count++
		}
		resultCh <- count
	}()

	for i := 0; i < 1000; i++ {
		taskCh <- struct{}{}
	}
	close(taskCh)
	fmt.Println(<-resultCh)
}
```
特点：count只在一个协程内修改，**没有共享可变状态，天然无竞态**，是本章最推崇的思路：隔离可变状态。

### 方案C：带上下文控制生命周期（生产必备）

```go
package main

import (
	"context"
	"fmt"
	"sync"
)

func worker(ctx context.Context, taskCh <-chan int, wg *sync.WaitGroup) {
	defer wg.Done()
	for {
		select {
		case <-ctx.Done():
			fmt.Println("worker exit")
			return
		case task, ok := <-taskCh:
			if !ok {
				return
			}
			_ = task
		}
	}
}

func main() {
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()

	var wg sync.WaitGroup
	taskCh := make(chan int, 10)
	for i := 0; i < 3; i++ {
		wg.Add(1)
		go worker(ctx, taskCh, &wg)
	}

	// 发任务
	for i := 0; i < 5; i++ {
		taskCh <- i
	}
	// 通知退出
	cancel()
	wg.Wait()
	close(taskCh)
}
```
重点：所有goroutine必须有退出通路，杜绝goroutine泄漏。

## 三、并发设计原则（落地判断清单）
✅ 优先做

1. 尽量让每个goroutine持有私有可变数据，不跨协程共享；
2. 必须共享时：优先channel通信，其次mutex；
3. 所有长驻goroutine都绑定`context.Context`做停止信号；
4. 使用`sync.WaitGroup`等待协程，禁止用sleep等待；
5. 并发代码单独写测试，开启`-race`检测，纳入CI；
6. 限制并发数量（worker池），不无限go。

❌ 禁止/谨慎

1. 随手`go func(){}`不做退出控制；
2. 跨协程传递指针指向可变结构体；
3. 锁嵌套、持有锁的时候做IO（容易阻塞、死锁）；
4. 依赖调度时序写业务逻辑（假设协程按固定顺序执行）；
5. 用time.Sleep做同步手段。

## 四、团队Go并发规范（可直接放进编码规范文档）

1. 新增goroutine必须回答三个问题：什么时候启动？什么时候退出？谁负责等待它结束？
2. 共享可变结构体跨goroutine传递，必须评审，优先改成拷贝或者channel传递；
3. 并发相关代码，单元测试必须加`-race`检测；
4. 协程池、消费队列统一封装，不散落到处go；
5. 锁必须尽量缩小临界区；禁止在锁内调用外部业务方法、网络请求；
6. 对外提供的异步接口，一律支持ctx，支持取消、超时。

## 五、费曼自检题

1. 并发和并行的区别是什么？为什么并发会引入很难复现的bug？
2. 书中说共享可变状态是根源，Go的channel方案是怎么解决这个问题的？
3. 你日常写Go的时候，有没有goroutine泄漏的场景？怎么系统性避免？
4. 什么时候适合用Mutex，什么时候优先Channel？怎么做取舍？
5. `-race`检测器能捕获哪些并发问题，哪些时序bug它依然发现不了？
