# 函数与职责

> 函数应该只做一件事。做好这件事。只做这一件事。

## 单一职责

判断一个函数是否"只做一件事"的实用方法：**能否用一句简短的话描述它，而不用"并且"或"然后"**。

```python
# 坏：做了三件事——校验、计算、保存
def process_order(order):
    if not order.items:
        raise ValueError("empty order")
    total = sum(i.price * i.qty for i in order.items)
    db.save(order.id, total)
    send_email(order.customer, total)

# 好：拆分成单一职责的函数
def process_order(order):
    validate_order(order)
    total = calculate_total(order.items)
    persist_order(order, total)
    notify_customer(order.customer, total)
```

## 短小

函数的第一规则是短小，第二规则是更短小。经验值：**20 行以内**最好。

!!! note "短小的好处"
    - 一屏能看完，不需要滚动
    - 逻辑一目了然
    - 命名更容易（职责单一）

## 参数越少越好

参数越多，函数越难理解和测试。

| 参数数量 | 建议 |
|----------|------|
| 0（零元） | 最理想 |
| 1（一元） | 很好 |
| 2（二元） | 可以接受 |
| 3（三元） | 需要警惕 |
| 3+ | 应该重构，考虑传入对象 |

## 无副作用

函数应该避免隐藏的副作用：

!!! warning "副作用示例"
    - 修改传入的参数对象
    - 修改全局变量
    - 偷偷写日志/发请求

    如果函数要做这些，应该在名字里说明，或者显式地作为返回值暴露。

## 小结

- 单一职责：一句话能说清
- 短小：一屏能看完
- 少参数：最好 0-2 个
- 无副作用：输入输出可预测
