# 第11章 系统

> 前置说明：本章核心——**整洁的代码只是一部分，我们还要构建整洁的系统；先把系统搭对，再实现细节。区分「架构关注点」和「实现关注点」**

## 一、本章核心主旨（原文提炼）
很多团队埋头写干净函数、结构体，但是系统本身一团糟：

- 业务代码混着初始化、配置、依赖创建逻辑
- 硬编码依赖，无法单元测试
- 启动流程混乱，组件耦合在一起，改一处牵动全链路
- 分不清：**构造对象（创建）、使用对象、销毁对象** 三个阶段

核心信条：

> 软件系统和物理系统一样，需要**分离构造与使用**；架构要把「启动」和「运行时业务逻辑」拆开。
> 系统应当支持优雅关闭、依赖注入、配置外置、可插拔，而不是全部揉在业务代码里。

重点概念清单：

1. 分离构造与使用（Separate Construction from Use）
2. 依赖注入 DI（Dependency Injection）
3. 工厂模式、抽象工厂
4. 可配置性：不要硬编码常量
5. 横切关注点（日志、监控、链路追踪、熔断）和业务逻辑解耦
6. 优雅启动 & 优雅关闭（Go 里非常关键：context、signal、waitgroup）
7. 面向切面思想（Go 没有原生AOP，用装饰器/中间件实现）
8. 不要过早优化，但要预留扩展点

⚠️ 原文坑点提醒：作者反对“大而全的复杂框架”，不是让你上重型DI容器；**Go优先简单DI、手动注入，少用反射容器**，这是和Java很大的区别。

## 二、时序图：坏方案（构造+使用混在一起，腐化链路）

```mermaid
sequenceDiagram
    participant main
    participant DB
    participant Redis
    participant Service
    participant Handler
    Note over main,Handler: ❌ 坏写法：main/handler内部直接new依赖
    main->>DB: db, err := sql.Open(硬编码DSN)
    main->>Redis: rdb := redis.NewClient(硬编码Addr)
    main->>Service: svc := &Service{db, rdb}
    main->>Handler: h := &Handler{svc}
    Note over Handler: 开发新增接口
    Handler->>DB: 直接在Handler里新建DB连接！
    Handler->>Redis: 直接在Handler里新建Redis客户端！
    Note over DB,Redis: 连接泄漏、无法mock、单元测试写不了
    Note over main,Handler: 迭代几次后：依赖创建散落各处，启动顺序失控
```

## 三、时序图：整洁方案（构造阶段 → 使用阶段分离）

```mermaid
sequenceDiagram
    participant main
    participant Config
    participant Builder
    participant DB
    participant Redis
    participant Service
    participant Handler
    participant HTTP
    Note over main,HTTP: ✅ 标准两段式：构造期（build）→ 使用期（run）
    main->>Config: 加载配置（env/yml，不硬编码）
    main->>Builder: builder.New(conf)
    Builder->>DB: 构建db实例，一次创建
    Builder->>Redis: 构建rdb实例，一次创建
    Builder->>Service: 注入db、rdb，生成service
    Builder->>Handler: 注入service，生成handler
    Builder-->>main: 返回组装好的app实例
    Note over main: 【构造阶段结束，不再new业务依赖】
    main->>HTTP: app.Run() 进入使用阶段
    HTTP->>Handler: 请求进来，复用已注入实例
    Handler->>Service: 调用业务
    Service->>DB: 复用全局db连接池
    Service->>Redis: 复用redis客户端
    Note over main,HTTP: 退出信号到来：app.Stop()
    main->>DB: db.Close()
    main->>Redis: rdb.Close()
```

## 四、Go正反代码示例

### ❌ 反面示例：构造和使用耦合（散落在handler里）

```go
// handler/user.go
package handler

import (
	"database/sql"
	"net/http"
	"redis"
)

func GetUser(w http.ResponseWriter, r *http.Request) {
	// 问题：业务逻辑内部创建依赖！每次请求都可能新建连接
	db, _ := sql.Open("mysql", "root:123@tcp(127.0.0.1:3306)/test")
	rdb := redis.NewClient(&redis.Options{Addr: "127.0.0.1:6379"})
	// 业务查询...
	_, _ = db.Query("select * from user")
	_ = rdb.Get(r.Context(), "user:1")
}
```
问题清单：

1. DSN硬编码
2. 无法mock db做单元测试
3. 连接没有统一管理，容易泄漏
4. 想换存储，要改所有handler

### ✅ 正面示例：分离构造 & 依赖注入（Go推荐简单DI，无反射）

```go
// config/app.go 配置结构
type Config struct {
	MySQLDSN string
	RedisAddr string
}

// repo 依赖
type UserRepo struct {
	db *sql.DB
	rdb *redis.Client
}
func NewUserRepo(db *sql.DB, rdb *redis.Client) *UserRepo {
	return &UserRepo{db: db, rdb: rdb}
}

// service
type UserService struct {
	repo *UserRepo
}
func NewUserService(repo *UserRepo) *UserService {
	return &UserService{repo: repo}
}

// handler
type UserHandler struct {
	svc *UserService
}
func NewUserHandler(svc *UserService) *UserHandler {
	return &UserHandler{svc: svc}
}

// app 组装器（构造阶段集中在这里）
type App struct {
	DB *sql.DB
	Redis *redis.Client
	UserHandler *UserHandler
}
func NewApp(conf Config) (*App, error) {
	db, err := sql.Open("mysql", conf.MySQLDSN)
	if err != nil {
		return nil, err
	}
	rdb := redis.NewClient(&redis.Options{Addr: conf.RedisAddr})
	repo := NewUserRepo(db, rdb)
	svc := NewUserService(repo)
	h := NewUserHandler(svc)
	return &App{
		DB: db,
		Redis: rdb,
		UserHandler: h,
	}, nil
}
func (a *App) Stop() {
	_ = a.DB.Close()
	_ = a.Redis.Close()
}

// main 只负责加载配置 → 构造App → 运行 + 监听退出信号
func main() {
	conf := Config{
		MySQLDSN: os.Getenv("MYSQL_DSN"),
		RedisAddr: os.Getenv("REDIS_ADDR"),
	}
	app, err := NewApp(conf)
	if err != nil {
		log.Fatal(err)
	}
	defer app.Stop()
	// 使用阶段：注册路由，启动http server
	http.HandleFunc("/user", app.UserHandler.GetUser)
	log.Println("server start")
	_ = http.ListenAndServe(":8080", nil)
}
```

## 五、本章配套落地团队规范（可直接放进Go编码规范文档）

1. **所有外部依赖（DB、Redis、MQ、HTTP客户端）统一在App组装层创建，业务Handler/Service内部禁止新建连接**
2. 配置全部外置：环境变量、yaml、nacos/apollo；代码禁止硬编码地址、账号、开关
3. 依赖注入优先手动传参，**非必要不引入反射式DI容器**（适配Go简洁哲学）
4. 系统必须实现优雅关闭：监听 SIGINT/SIGTERM，用context传递取消信号，等待后台任务完成再关闭资源
5. 横切能力（日志、metrics、trace、限流、熔断）使用中间件/装饰器，不侵入业务主流程
6. 区分：启动校验（数据库连通性、配置合法性）放在NewApp，不要埋在业务请求里
7. 工厂仅用于复杂对象创建；简单依赖直接构造函数注入，不盲目套工厂模式

## 六、费曼自检题（读完本章用来输出自测）

1. 用大白话讲清楚：**什么叫分离构造与使用？为什么Go微服务里这件事特别重要？**
2. 如果你发现团队里有handler内部直接打开DB连接，你重构的步骤是什么？
3. Go没有AOP，我们可以用哪些方式实现横切关注点解耦？举一个你项目里的例子
4. 优雅启动和优雅关闭分别解决系统层面的哪些故障问题？
5. 什么时候适合引入工厂？什么时候直接New + 注入就够了？
