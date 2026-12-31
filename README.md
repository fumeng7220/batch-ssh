# 批量 SSH 工具

对多台机器并行执行同一条命令、批量上传/下载文件、测试连通性。
只依赖系统自带的 `ssh`/`scp`,不用 pip 装包。密码登录需要额外装 `sshpass`。

## 用法

1. 复制 `hosts.example.json` 为 `hosts.json`,改成你自己的机器清单(密钥路径、端口、用户)。
2. 运行:

```bash
python3 batch_ssh.py ping                      # 测试所有机器连通性
python3 batch_ssh.py run "uptime; df -h /"     # 批量执行命令
python3 batch_ssh.py run "apt update && apt -y upgrade"
python3 batch_ssh.py upload ./app.tar.gz /root/          # 批量上传
python3 batch_ssh.py download /var/log/app.log app.log   # 批量下载(自动加机器名前缀)
python3 batch_ssh.py --only altare run "hostname"        # 只对名字含 altare 的机器
python3 batch_ssh.py -j 20 -t 10 run "echo hi"           # 并发20,连接超时10秒
```

## 说明

- 输出按机器分组,最后汇总成功台数;有失败时退出码为 1,方便脚本判断。
- 密钥登录优先(清单里填 `key`);填 `password` 则走 sshpass。
- `hosts.json` 里如果有密码,别提交到公开仓库。
