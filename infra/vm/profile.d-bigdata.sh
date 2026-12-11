# TrendRadar bigdata environment (Ubuntu VM)
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export HADOOP_HOME=/opt/bigdata/hadoop
export HADOOP_CONF_DIR=$HADOOP_HOME/etc/hadoop
export YARN_CONF_DIR=$HADOOP_CONF_DIR
export HIVE_HOME=/opt/bigdata/hive
export HIVE_CONF_DIR=$HIVE_HOME/conf
export SPARK_HOME=/opt/bigdata/spark
export KAFKA_HOME=/opt/bigdata/kafka

export HADOOP_LOG_DIR=/data/logs/hadoop
export YARN_LOG_DIR=/data/logs/yarn
export HADOOP_PID_DIR=/data/hadoop/pids
export YARN_PID_DIR=/data/hadoop/pids

export PYSPARK_PYTHON=/usr/bin/python3
export PYSPARK_DRIVER_PYTHON=/usr/bin/python3

export PATH=$JAVA_HOME/bin:$HADOOP_HOME/bin:$HADOOP_HOME/sbin:$HIVE_HOME/bin:$SPARK_HOME/bin:$KAFKA_HOME/bin:$PATH
