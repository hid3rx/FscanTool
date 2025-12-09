# 介绍

使用fscan扫描大批量资产时经常发现fscan有崩溃现象，如果是晚上挂在VPS上扫描，一旦fscan崩溃，整晚扫描时间就浪费了，因此制作了这样一个小工具。

该工具主要功能是把一次性扫描大量资产的机制转变为队列扫描，该工具会启动1个或多个fscan进程，每个fscan进程会从队列中提取一个IP或域名，并对其扫描。

这样做的好处是一旦fscan进程在扫描某个资产时崩溃，该工具就会跳过该资产，重新拉起一个fscan进程继续扫描。

# 用法

```
python3 fscan.py targets.txt logdir
python3 fscan.py 1.1.1.1/24 logdir
python3 fscan.py 1.1.1.1 logdir
```

注意：logdir是目录名称，用于保存扫描结果
