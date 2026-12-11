#!/usr/bin/env bash
# 初始化 HDFS 目录；在 VM 上以 ubuntu 用户执行。
set -euo pipefail

hdfs dfs -mkdir -p /warehouse /trendradar/raw /checkpoints /spark-events /user/ubuntu /tmp
hdfs dfs -chmod 1777 /tmp
hdfs dfs -chmod -R 775 /warehouse /trendradar /checkpoints /spark-events
hdfs dfs -chown -R ubuntu:ubuntu /warehouse /trendradar /checkpoints /spark-events /user/ubuntu
hdfs dfs -ls /
hdfs dfsadmin -report | sed -n '1,25p'
