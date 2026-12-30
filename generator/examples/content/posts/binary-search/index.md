---
title: 二分查找的区间
date: 2025-12-31
tags: [算法, 数学]
categories: 计算机科学
---

## 在有序数组中查找

在升序数组中寻找第一个大于或等于目标值的位置。用半开区间 $[l,r)$ 表示仍待检查的元素，初始时 $l=0$，$r=n$。

## 缩小区间

若中点元素小于目标值，令 $l=m+1$，否则令 $r=m$。当两端相遇时，$l$ 就是插入位置。如果所有元素都小于目标值，结果为 $n$。

::: {.algorithm #alg-binary-search title="Binary Search for a Lower Bound"}
- $(l,r) \gets (0,n)$
- **while** $l < r$ **do**
  - $m \gets \lfloor(l+r)/2\rfloor$
  - **if** $A[m] < x$ **then**
    - $l \gets m+1$
  - **else**
    - $r \gets m$
- **return** $l$
:::

在[](#alg-binary-search)的[第 4 行](#alg-binary-search-L4)，若 $A[m]=x$，仍要在左侧寻找更早出现的 $x$。
