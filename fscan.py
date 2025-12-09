# coding=utf-8

import argparse, ipaddress, os, re, shlex, subprocess, threading, time, traceback
import validators
from concurrent import futures

#
# =================== [ 全局设置 ] ===================
#

configs = \
{
    # fscan的命令行参数
    "cmdline": "./fscan -h {address} -t 50 -nobr -p 1-10000 -o {logfile}",
    
    # 同时启动多少个fscan实例
    "threads": 16,
    
    # 统一储存的日志文件
    "logfile": "all.txt",
    
    # 完成扫描的目标会被记录到这个文件里
    "finished": "finished.txt"
}

# 互斥锁
locks = {
    "log": threading.Lock(),
}

#
# =================== [ 功能函数 ] ===================
#

# 日志输出
def log(message: str, logfile: str):
    print(message)
    with open(logfile, "a", encoding="utf-8") as fout:
        fout.write(message + "\n")

#
# =================== [ 扫描函数 ] ===================
#

def fscan(address, logdir):
    try:
        cmdline = configs["cmdline"].format(address=address, logfile=f"{logdir}/{address}.txt")
        cmdline = shlex.split(cmdline)
        process = subprocess.Popen(cmdline, shell=False, text=True, encoding="utf-8", stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        stdout, stderr = process.communicate()
        # 删除前7行Logo字符串
        lines = stderr.splitlines()
        if len(lines) > 7:
            stderr = "\n".join(lines[7:])
        else:
            stderr = ""
    except FileNotFoundError:
        stderr = f"[x] The fscan executable file does not exist."
    except subprocess.CalledProcessError as e:
        stderr = f"[x] The fscan process crashed: {e.stderr}"
    except Exception as e:
        stderr = f"[x] An unknown error occurred: {e}\n"
        stderr += traceback.format_exc()
    finally:
        # 输出到屏幕和文件
        now = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
        with locks["log"]:
            log(f"\n=============== [{address} / finish at {now}] ===============\n", f'{logdir}/{configs["logfile"]}')
            if stdout:
                log(stdout, f'{logdir}/{configs["logfile"]}')
            if stderr:
                log(stderr, f'{logdir}/{configs["logfile"]}')
            # 记录该目标已完成扫描
            with open(f'{logdir}/{configs["finished"]}', "a", encoding="utf-8") as fout:
                fout.write(address + "\n")

#
# =================== [ 启动多线程扫描 ] ===================
#

# 并发运行扫描函数
def concurrent_run(executor, tasks, addresses, logdir):
    for address in addresses:
        # 如果队列过长就等待
        if len(tasks) >= configs["threads"]:
            _, tasks = futures.wait(tasks, return_when=futures.FIRST_COMPLETED)
        # 新建线程
        tasks.add(executor.submit(fscan, address, logdir))

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Fscan queue tool')
    parser.add_argument("target", help="IP target or file")
    parser.add_argument("logdir", help="Log output directory")
    args = parser.parse_args()
    if args.target and args.logdir:
        addresses = []
        # 参数是文件
        if os.path.exists(args.target):
            with open(args.target, "r", encoding="utf-8") as fin:
                for line in fin:
                    line = line.strip()
                    if validators.ip_address.ipv4(line, cidr=True, strict=False):
                        for address in ipaddress.ip_network(line, strict=False):
                            addresses.append(str(address))
                    elif validators.ip_address.ipv4(line, cidr=False, strict=True):
                        addresses.append(line)
                    elif validators.domain(line):
                        addresses.append(line)
                    else:
                        print(f"[!] {line} is not a valid IP address.")
        # 参数是IP段
        elif validators.ip_address.ipv4(args.target, cidr=True, strict=False):
            for address in ipaddress.ip_network(args.target, strict=False):
                addresses.append(str(address))
        # 参数是IP
        elif validators.ip_address.ipv4(args.target, cidr=False, strict=True):
            addresses.append(args.target)
        # 参数是域名
        elif validators.domain(args.target):
            addresses.append(args.target)
        # 参数既不是文件也不是IP
        else:
            print(f"[!] {args.target} is not a valid IP address.")
        # 检查扫描列表是否为空
        if len(addresses) == 0:
            print("[!] The scan queue is empty, exiting.")
            os._exit(0)
        # 创建日志目录
        if not os.path.exists(args.logdir):
            os.mkdir(args.logdir)
        # 去除已完成扫描的目标
        finished = []
        if os.path.exists(f'{args.logdir}/{configs["finished"]}'):
            with open(f'{args.logdir}/{configs["finished"]}', "r", encoding="utf-8") as fin:
                for line in fin:
                    line = line.strip()
                    if not line:
                        continue
                    finished.append(line)
        addresses = [x for x in addresses if x not in finished]
        # 多线程扫描
        tasks = set()
        with futures.ThreadPoolExecutor(max_workers=configs["threads"]) as executor:
            try:
                concurrent_run(executor, tasks, addresses, args.logdir)
                print("[!] Wait for all threads exit.")
                futures.wait(tasks, return_when=futures.ALL_COMPLETED)
            except KeyboardInterrupt:
                print("[!] Get Ctrl-C, wait for all threads exit.")
                futures.wait(tasks, return_when=futures.ALL_COMPLETED)
    else:
        parser.print_help()
