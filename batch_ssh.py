#!/usr/bin/env python3
"""批量 SSH 工具:对多台机器并行执行同一条命令,或批量上传/下载文件。
只依赖系统自带的 ssh/scp,无需 pip 安装任何包。密钥登录优先,也支持密码(需 sshpass)。
"""
import argparse, concurrent.futures, json, os, subprocess, sys, time

def load_hosts(path):
    with open(path, encoding='utf-8') as f:
        data = json.load(f)
    hosts = data['hosts'] if isinstance(data, dict) else data
    for h in hosts:
        h.setdefault('port', 22); h.setdefault('user', 'root'); h.setdefault('name', h['host'])
    return hosts

def ssh_args(h, timeout):
    args = ['ssh','-p',str(h['port']),'-o',f'ConnectTimeout={timeout}',
            '-o','StrictHostKeyChecking=accept-new','-o','BatchMode=yes']
    if h.get('key'): args += ['-i', os.path.expanduser(h['key']), '-o','IdentitiesOnly=yes']
    if h.get('password'):
        args = ['sshpass','-p',h['password']] + [a for a in args if a != 'BatchMode=yes' and a != '-o']
        # 上面过滤会误删 -o,重新组装更稳妥:
        args = ['sshpass','-p',h['password'],'ssh','-p',str(h['port']),
                '-o',f'ConnectTimeout={timeout}','-o','StrictHostKeyChecking=accept-new']
        if h.get('key'): args += ['-i', os.path.expanduser(h['key'])]
    args.append(f"{h['user']}@{h['host']}")
    return args

def run_one(h, command, timeout):
    t0 = time.time()
    try:
        p = subprocess.run(ssh_args(h, timeout) + [command],
                           capture_output=True, text=True, timeout=timeout + 60)
        return h, p.returncode, p.stdout, p.stderr, time.time() - t0
    except subprocess.TimeoutExpired:
        return h, -1, '', '超时', time.time() - t0
    except FileNotFoundError as e:
        return h, -2, '', f'缺少命令: {e.filename}(密码登录需要安装 sshpass)', time.time() - t0

def scp_one(h, src, dst, upload, timeout):
    target = f"{h['user']}@{h['host']}:{dst if upload else src}"
    local = src if upload else dst
    args = ['scp','-P',str(h['port']),'-o',f'ConnectTimeout={timeout}',
            '-o','StrictHostKeyChecking=accept-new']
    if h.get('key'): args += ['-i', os.path.expanduser(h['key'])]
    if h.get('password'): args = ['sshpass','-p',h['password']] + args
    args += [local, target] if upload else [target, local]
    t0 = time.time()
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout + 300)
        return h, p.returncode, p.stdout, p.stderr, time.time() - t0
    except subprocess.TimeoutExpired:
        return h, -1, '', '超时', time.time() - t0

def report(results):
    ok = 0
    for h, code, out, err, dt in results:
        status = 'OK ' if code == 0 else 'FAIL'
        if code == 0: ok += 1
        print(f"\n===== [{status}] {h['name']} ({h['user']}@{h['host']}:{h['port']}) {dt:.1f}s =====")
        if out.strip(): print(out.rstrip())
        if err.strip(): print('[stderr]', err.rstrip())
    print(f"\n完成: {ok}/{len(results)} 台成功")
    return 0 if ok == len(results) else 1

def main():
    ap = argparse.ArgumentParser(description='批量 SSH:并行对多台机器执行命令 / 传文件')
    ap.add_argument('-f','--hosts', default='hosts.json', help='主机清单 JSON(默认 hosts.json)')
    ap.add_argument('-j','--jobs', type=int, default=10, help='并发数(默认 10)')
    ap.add_argument('-t','--timeout', type=int, default=15, help='连接超时秒数(默认 15)')
    ap.add_argument('--only', help='只对名字包含此关键字的机器执行')
    sub = ap.add_subparsers(dest='cmd', required=True)
    r = sub.add_parser('run', help='批量执行命令'); r.add_argument('command', nargs='+')
    u = sub.add_parser('upload', help='批量上传文件'); u.add_argument('src'); u.add_argument('dst')
    d = sub.add_parser('download', help='批量下载文件(本地文件名自动加机器名前缀)'); d.add_argument('src'); d.add_argument('dst')
    p = sub.add_parser('ping', help='测试所有机器 SSH 连通性')
    a = ap.parse_args()
    hosts = load_hosts(a.hosts)
    if a.only: hosts = [h for h in hosts if a.only in h['name']]
    if not hosts: print('没有匹配的机器'); return 2
    print(f'共 {len(hosts)} 台机器,并发 {a.jobs}')
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs) as ex:
        if a.cmd == 'run':
            futs = [ex.submit(run_one, h, ' '.join(a.command), a.timeout) for h in hosts]
        elif a.cmd == 'ping':
            futs = [ex.submit(run_one, h, 'echo pong && hostname && uptime', a.timeout) for h in hosts]
        elif a.cmd == 'upload':
            futs = [ex.submit(scp_one, h, a.src, a.dst, True, a.timeout) for h in hosts]
        else:
            futs = [ex.submit(scp_one, h, a.src, f"{h['name']}-{a.dst}", False, a.timeout) for h in hosts]
        results = [f.result() for f in futs]
    return report(results)

if __name__ == '__main__':
    sys.exit(main())
