import ctypes
import os
import threading
import time
from pathlib import Path

import pystray
from loguru import logger
from PIL import Image, ImageDraw
from ping3 import ping
from pystray import MenuItem as item

# 配置参数
TIMEOUT_SEC = 30             # 30 秒内, 手机不在同一 局域网 下则锁屏
PHONE_IP = "192.168.1.100"   # 手机 局域网 IP 

# 日志文件路径
BASE_DIR = Path(__file__).resolve().parent
LOG_PATH = BASE_DIR / "logs/autolock.log"

# 初始化 loguru
logger.add(
    LOG_PATH,
    rotation="1 MB",        # 单个日志文件最大 2MB
    retention=5,            # 最多保留 5 个日志文件（可选）
    encoding="utf-8",
    enqueue=True,               # 多线程安全
    backtrace=True,             # 显示完整报错栈
    diagnose=True               # 错误分析
)

logger.info("程序启动")

paused = False
running = True

class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [
        ('cbSize', ctypes.c_uint),
        ('dwTime', ctypes.c_uint),
    ]


def get_idle_duration():
    """获取系统空闲时长（毫秒）"""
    last_input_info = LASTINPUTINFO()
    last_input_info.cbSize = ctypes.sizeof(last_input_info)
    ctypes.windll.user32.GetLastInputInfo(ctypes.byref(last_input_info))
    return ctypes.windll.kernel32.GetTickCount() - last_input_info.dwTime


def create_image(color: str):
    """根据颜色创建托盘图标"""
    img = Image.new('RGB', (64, 64), color)  # 整体背景换颜色
    d = ImageDraw.Draw(img)
    d.rectangle((16, 16, 48, 48), fill="white")
    return img


def toggle_pause(icon, menu_item):   # 修改参数名，避免与 item 冲突
    global paused
    paused = not paused

    # 更新图标
    new_color = "red" if paused else "green"
    icon.icon = create_image(new_color)
    icon.title = f"状态：{'暂停' if paused else '运行'}"

    # 重新创建菜单
    icon.menu = pystray.Menu(
        item("暂停/恢复", toggle_pause),
        item("打开本脚本", open_script),
        item("打开日志", open_log),
        item("退出", quit_app)
    )
    icon.update_menu()

    logger.info(f"切换暂停状态：{paused}, 图标颜色：{new_color}")


def open_log(icon, item):
    os.startfile(str(LOG_PATH))
    logger.info("打开日志")

def open_script(icon, item):
    os.startfile(str(BASE_DIR / "main.py"))
    logger.info("打开 main.py")


def quit_app(icon, item):
    """退出程序"""
    global running
    running = False
    logger.info("程序退出")
    icon.stop()


def monitor():
    noresp_cont = 0
    norm_cont = 0
    while running:
        if not paused:
            idle_ms = get_idle_duration()
            idle_sec = idle_ms / 1000
            delay = ping(PHONE_IP, timeout=1)

            if not delay or delay is None:
                norm_cont = 0     # 重置正常情况计数
                noresp_cont += 1  # 增加异常响应计数
                logger.info(f"system free: {idle_sec:.3f} s, {PHONE_IP}: 无响应 {delay}")
                
                if idle_ms > TIMEOUT_SEC * 1000 and noresp_cont > 3:
                    logger.info("锁屏")
                    ctypes.windll.user32.LockWorkStation()
            else:
                noresp_cont = 0   # 重置异常响应计数
                norm_cont += 1    # 累加正常情况计数
                if norm_cont % 30 == 0:  # 减少正常日志输出, 30 个循环打印一次
                    logger.info(f"system free: {idle_sec:.3f} s, {PHONE_IP}: {delay:.3f} ms")
                
        time.sleep(1)


def main():
    logger.info("托盘启动")

    icon = pystray.Icon(
        "AutoLock",
        create_image("green"),  # 初始非暂停状态
        "工位自动锁屏",
        menu=pystray.Menu(
            item("暂停/恢复", toggle_pause),
            item("修改配置", open_script),
            item("打开日志", open_log),
            item("退出", quit_app)
        )
    )

    thread = threading.Thread(target=monitor, daemon=True)
    thread.start()

    icon.run()
    logger.info("托盘退出")


if __name__ == "__main__":
    main()
