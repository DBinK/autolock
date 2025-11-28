import ctypes
import time
import threading
from ping3 import ping
import pystray
from pystray import MenuItem as item
from PIL import Image, ImageDraw
from loguru import logger
from pathlib import Path

# 配置参数
TIMEOUT_SEC = 15
PHONE_IP = "192.168.1.127"

# 日志文件路径
BASE_DIR = Path(__file__).resolve().parent
LOG_PATH = BASE_DIR / "logs/autolock.log"

# 初始化 loguru
logger.add(
    LOG_PATH,
    rotation="1 week",          # 一周切割一次日志
    retention="4 weeks",        # 保存 4 周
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


def create_image():
    """创建托盘图标"""
    img = Image.new('RGB', (64, 64), "black")
    d = ImageDraw.Draw(img)
    d.rectangle((16, 16, 48, 48), fill="white")
    return img


def toggle_pause(icon, item):
    """切换暂停/恢复状态"""
    global paused
    paused = not paused
    item.text = "继续" if paused else "暂停"
    icon.visible = True
    logger.info(f"切换暂停状态：{paused}")


def quit_app(icon, item):
    """退出程序"""
    global running
    running = False
    logger.info("程序退出")
    icon.stop()


def monitor():
    while running:
        if not paused:
            idle_ms = get_idle_duration()
            delay = ping(PHONE_IP, timeout=1)

            logger.info(f"空闲时间: {idle_ms} ms, 延迟: {delay:.2f}")

            if idle_ms > TIMEOUT_SEC * 1000 and delay is None:
                logger.info("锁屏")
                ctypes.windll.user32.LockWorkStation()
        else:
            logger.info("暂停中...")

        time.sleep(1)


def main():
    logger.info("托盘启动")

    icon = pystray.Icon(
        "AutoLock",
        create_image(),
        "自动锁屏",
        menu=pystray.Menu(
            item("暂停", toggle_pause),
            item("退出", quit_app)
        )
    )

    thread = threading.Thread(target=monitor, daemon=True)
    thread.start()

    icon.run()
    logger.info("托盘退出")


if __name__ == "__main__":
    main()
