# 注释与文档

> 别给坏代码写注释——重写它。

## 注释的正确定位

注释应该是**补充说明**，而不是代码的拐杖。如果代码需要注释才能看懂，第一反应应该是重构代码，而不是加注释。

```python
# 坏：注释在解释糟糕的代码
# 遍历 items，如果 item 的 price 大于 100 就打 9 折，然后累加到 total
for i in items:
    t += i.price * (0.9 if i.price > 100 else 1)

# 好：代码自己说话，不需要注释
def discounted_price(item):
    return item.price * 0.9 if item.price > 100 else item.price

total = sum(discounted_price(item) for item in items)
```

## 好注释 vs 坏注释

=== "值得写的注释"

    - **意图**：为什么这么做（而不是做了什么）
    - **警示**：某个坑、某个约束
    - **法律**：版权、许可证
    - **TODO**：标记待办（但要定期清理）

=== "不该写的注释"

    - **复述代码**：`i += 1  # 给 i 加 1`
    - **过时信息**：代码改了注释没改
    - **注释掉的代码**：用版本控制，别留在代码里
    - **个人情绪**：`// 这里我调了三小时，别动！`

## 文档字符串

公开 API 应该有 docstring，说明用途、参数、返回值：

```python
def calculate_discount(price: float, vip: bool = False) -> float:
    """计算商品折扣后的价格。

    Args:
        price: 原价，必须非负。
        vip: 是否为 VIP 客户，VIP 额外 95 折。

    Returns:
        折扣后的价格。

    Raises:
        ValueError: 当 price 为负数时。
    """
    if price < 0:
        raise ValueError("price must be non-negative")
    rate = 0.85 if vip else 1.0
    return price * rate
```

## 小结

- 优先让代码自我表达
- 注释解释"为什么"，不解释"是什么"
- 保持注释与代码同步——过时的注释比没有更糟
