# 命名之道

> 好的命名是最便宜的重构——它不改变任何逻辑，却能让代码立刻变得清晰。

## 命名为什么重要

名字是代码的**第一层文档**。读者最先看到的就是名字，它决定了读者是否需要继续往下看实现。

```python
# 坏：读者必须看实现才知道 d 是什么
d = 86400 * 7

# 好：名字直接说明了意图
SECONDS_PER_WEEK = 86400 * 7
```

## 核心原则

### 1. 名副其实

名字应该准确描述变量/函数**代表什么**，而不是随便起一个。

!!! warning "避免这些"
    - `data`、`info`、`temp` —— 什么都没说
    - `a`、`b`、`c` —— 只有数学语境可以接受
    - `flag` —— 什么标志？

### 2. 可搜索

好的名字能被全局搜索到，这是 IDE 重构的基础。

```python
# 坏：魔法数字，无法搜索含义
if status == 3:
    ...

# 好：语义明确
if status == OrderStatus.SHIPPED:
    ...
```

### 3. 用领域词汇

优先使用问题领域的术语，让代码和业务对话。

| 不推荐 | 推荐 | 理由 |
|--------|------|------|
| `get_data()` | `fetch_user_profile()` | 说明了取什么数据 |
| `list1` | `active_orders` | 说明了内容 |
| `handle()` | `validate_checksum()` | 说明了动作 |

## 命名约定

=== "Python"

    - 变量/函数：`snake_case`
    - 类名：`PascalCase`
    - 常量：`UPPER_SNAKE_CASE`
    - 私有：前缀 `_`

=== "JavaScript / TypeScript"

    - 变量/函数：`camelCase`
    - 类名/组件：`PascalCase`
    - 常量：`UPPER_SNAKE_CASE` 或 `camelCase`

## 实践练习

!!! tip "动手试试"
    打开你最近写的一个文件，找出所有单字母变量名和 `temp`/`data` 之类的名字，给它们起一个准确的名字。你会发现代码瞬间 readable 了很多。

## 小结

- 名字是意图的表达，不是标签
- 宁可长一点，也要准确
- 团队统一约定，保持一致
