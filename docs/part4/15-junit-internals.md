# 第15章 JUnit 内幕

> 前置回顾：第14章【持续/童子军规则】；本章原著以JUnit为载体讲解测试代码本身也要整洁，适配到Go就是 `testing` 包、单元测试写法，核心：**测试代码和业务代码同等重要，测试也是代码，一样要整洁**

## 一、本章主旨
很多团队误区：业务代码要讲究规范，测试代码随便写、复制粘贴、超长、混杂断言、没有清理，测试慢慢变成一堆难以维护的烂代码，最后大家不敢改测试、直接删掉测试。
本章核心论点：

1. 测试代码和生产代码同等优先级，它是你的安全网
2. 整洁测试三要素：可读性、可维护性、可复现
3. 测试有自己的模式：AAA（Arrange-Act-Assert 准备-执行-断言）
4. 测试越脏，越容易失效、越没人愿意维护；测试一旦失效，安全网就破了
5. 不要为了覆盖而写测试，测试用来描述行为、捕获边界

> Go适配重点：Go原生 `testing` 包没有JUnit那么多注解，但整洁测试的思想完全一致；子测试 `t.Run()`、`t.Parallel()`、断言封装、测试数据清理都是本章落地点。

## 二、Mermaid时序图：整洁测试 vs 臃肿测试的腐化链路

```mermaid
sequenceDiagram
    participant Dev as 开发
    participant Case as 测试用例
    participant Prod as 业务代码
    Note over Dev,Prod: ❌ 坏链路：测试随便写
    Dev->>Case: 复制旧case，堆变量、多个断言混在一起
    Dev->>Case: 硬编码数据、无清理逻辑
    loop 迭代
        Prod-->>Prod: 业务逻辑变更
        Dev->>Case: 随手改断言，不加注释
        Case-->>Case: 用例耦合、超长、报错信息模糊
    end
    Dev--x Case: 改业务时测试报错，看不懂，直接注释/删除测试

    Note over Dev,Prod: ✅ 好链路：测试也是整洁代码
    Dev->>Case: 按AAA拆分，t.Run拆分子用例
    Dev->>Case: 独立构造测试数据，t.Cleanup释放资源
    loop 迭代
        Prod-->>Prod: 业务逻辑变更
        Dev->>Case: 精准修改对应子用例，错误信息清晰
    end
    Case-->>Dev: 失败时直接告知哪个行为不满足，快速定位
```

## 三、核心概念拆解 + Go正反示例

### 3.1 测试的第一原则：可读性优先
测试代码阅读频率远高于编写频率。其他人（包括未来的你）要通过测试看懂**这个函数应该有什么行为**。
❌ 反面：一锅粥式测试（典型坏味道）

```go
func TestCalcOrderAmount(t *testing.T) {
    price := 100.0
    num := 2
    res := CalcOrderAmount(price, num)
    if res != 190 {
        t.Error("wrong")
    }
    price = 200
    num = 3
    res = CalcOrderAmount(price, num)
    if res != 570 {
        t.Error("wrong")
    }
    // 再加边界、折扣0、超大数量，全部堆在一个函数里
}
```
问题：

- 多个场景挤在一起，分不清哪个case失败
- 报错信息只有 `wrong`，不知道输入、预期、实际值
- 新增场景只能继续往下堆，越写越长

✅ 正面：使用 `t.Run()` 子测试，严格AAA

```go
func TestCalcOrderAmount(t *testing.T) {
    tests := []struct {
        name     string
        price    float64
        count    int
        want     float64
    }{
        {name: "正常订单，95折", price: 100, count: 2, want: 190},
        {name: "多件商品", price: 200, count: 3, want: 570},
        {name: "数量为0", price: 100, count: 0, want: 0},
    }
    for _, tt := range tests {
        t.Run(tt.name, func(t *testing.T) {
            // Arrange：准备，这里参数已经在结构体定义
            // Act：执行
            got := CalcOrderAmount(tt.price, tt.count)
            // Assert：断言，带上详细上下文
            if got != tt.want {
                t.Errorf("CalcOrderAmount(price=%v,count=%v) want=%v, got=%v",
                    tt.price, tt.count, tt.want, got)
            }
        })
    }
}
```
优势：

- 每个子用例有名字，失败直接打印case名称
- 输入/预期集中，一眼看懂该函数的契约
- 新增、删除场景互不干扰

### 3.2 测试隔离 & 清理（对应JUnit @After）
每个测试用例之间不能互相污染，一个case的残留数据不能影响另一个。
Go 使用 `t.Cleanup()` 自动回收资源（DB连接、临时文件、缓存）

```go
func TestUserRepo_Get(t *testing.T) {
    db := NewTestDB()
    t.Cleanup(func() {
        _ = db.Close()
    })
    repo := &UserRepo{DB: db}
    // Arrange: 插入测试数据
    uid := 1001
    _ = repo.Create(uid, "test")

    t.Run("查询存在用户", func(t *testing.T) {
        u, err := repo.Get(uid)
        if err != nil || u.Name != "test" {
            t.Fatalf("get fail uid=%d", uid)
        }
    })
}
```

> 禁止全局变量在测试之间共享状态，是Go测试最常见坑。

### 3.3 断言不要过度堆砌；一个测试验证一个行为
不是说一个测试函数只能一行断言，而是**一个子用例验证一条业务行为**。
坏：一个子用例同时查DB、校验字段、校验日志、校验缓存；一旦失败，原因混乱。
好：拆分不同子测试，分别验证读、写、缓存、错误分支。

### 3.4 测试的FIRST原则（本章重点，和第9章呼应）

- **Fast 快速**：测试跑的快，开发者才愿意频繁跑；DB/redis重型测试放到集成测试，单元测尽量mock
- **Independent 独立**：case之间无依赖，不保证执行顺序，单独跑任意一个都能过
- **Repeatable 可复现**：任何环境、任何时间运行结果一致，不依赖外部不稳定服务、本地特定数据
- **Self-Validating 自校验**：自动判断成功失败，不要人工看日志判断
- **Timely 及时**：和业务代码接近同一时间写，写完业务再补测试，更容易偷懒、写粗糙case

### 3.5 测试代码的坏味道清单（Go项目直接用于CR）

1. 超长测试函数，几十行没有拆分 `t.Run`
2. 模糊报错，只有 `t.Error("fail")`，不带入参、预期值
3. 测试之间共享全局变量、缓存、数据库数据
4. 业务逻辑写在测试里面，复杂计算埋在case中
5. 大量复制粘贴case，没有提取公共构造helper
6. 测试里面 sleep 轮询（不稳定，容易偶现失败）
7. 生产环境才有的硬编码配置写死在测试

## 四、配套流程图：写单元测试自检流程

```mermaid
flowchart LR
A[开始写测试] --> B{是否遵循AAA?}
B --否--> C[拆分：准备/执行/断言]
B --是--> D{多个场景?}
D --是--> E[t.Run拆分子测试，命名场景含义]
D --否--> F[单个case]
E & F --> G{资源需要释放?}
G --是--> H[t.Cleanup注册清理逻辑]
G --否--> I[跳过清理]
H & I --> J{断言信息是否包含输入、预期、实际}
J --否--> K[补全t.Errorf上下文]
J --是--> L[检查：是否独立，不依赖其他case]
L --> M[运行测试，确认可独立复现]
```

## 五、团队规范落地条款（可直接加入Go规范）

1. 单元测试也是代码，同样适用前面所有整洁原则：命名、函数长度、低耦合
2. 多场景测试必须使用 `t.Run()` 子测试，每个子测试名称描述业务行为，不用case1/case2
3. 外部资源（DB、redis、文件）必须用 `t.Cleanup` 做清理，禁止测试间状态污染
4. 断言错误信息必须携带：入参、预期值、实际返回值，便于定位
5. 单元测试优先mock外部依赖；慢速IO类用例标记为集成测试，分开执行
6. 禁止在单元测试使用 `time.Sleep` 做等待，改用mock或者同步等待抽象
7. 评审测试代码和评审业务代码标准一致，臃肿、不可读的测试同样需要打回

## 六、费曼自检题

1. 为什么测试代码不能随便写？它的价值是什么？
2. 解释FIRST原则，结合你写Go单元测试举反例
3. Go里面怎么保证测试用例之间互相隔离，不互相影响？
4. t.Run 子测试解决了什么痛点？
