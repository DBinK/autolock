import ctypes
import os
import sys
import threading
import time
import winreg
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

# 注册表相关常量 (开机启动配置)
RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
APP_NAME = "AutoLock"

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

def get_pythonw_path():
    python_dir = Path(sys.executable).parent
    pythonw = python_dir / "pythonw.exe"
    if not pythonw.exists():
        logger.warning("未找到 pythonw.exe，回退到 python.exe")
        return Path(sys.executable)
    return pythonw

def get_self_path():
    """ 返回写入注册表的启动命令 """
    pythonw = get_pythonw_path()
    script = Path(__file__).resolve()
    return f'"{pythonw}" "{script}"'

def is_autostart_enabled():
    """判断是否已开启开机自启"""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, APP_NAME)
            return True
    except FileNotFoundError:
        return False

def enable_autostart():
    with winreg.OpenKey(
        winreg.HKEY_CURRENT_USER,
        RUN_KEY_PATH,
        0,
        winreg.KEY_SET_VALUE
    ) as key:
        winreg.SetValueEx(
            key,
            APP_NAME,
            0,
            winreg.REG_SZ,
            get_self_path()
        )
    logger.info("已开启开机自启（pythonw）")

def disable_autostart():
    """关闭开机自启"""
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            RUN_KEY_PATH,
            0,
            winreg.KEY_SET_VALUE
        ) as key:
            winreg.DeleteValue(key, APP_NAME)
        logger.info("已关闭开机自启")
    except FileNotFoundError:
        pass

def refresh_menu(icon):
    """根据状态动态刷新托盘菜单"""
    autostart_text = "取消开机自启" if is_autostart_enabled() else "开机自启"
    pause_text = "恢复" if paused else "暂停"

    icon.menu = pystray.Menu(
        item(autostart_text, toggle_autostart),
        item(pause_text, toggle_pause),
        item("打开本脚本", open_script),
        item("打开日志", open_log),
        item("退出", quit_app)
    )
    icon.update_menu()

def toggle_autostart(icon, item):
    """托盘菜单：开关开机自启"""
    if is_autostart_enabled():
        disable_autostart()
    else:
        enable_autostart()

    refresh_menu(icon)


def toggle_pause(icon, menu_item):   # 修改参数名，避免与 item 冲突
    global paused
    paused = not paused

    # 更新图标
    new_color = "red" if paused else "green"
    icon.icon = create_image(new_color)
    icon.title = f"状态：{'暂停' if paused else '运行'}"

    # 重新创建菜单
    refresh_menu(icon)

    logger.info(f"切换暂停状态：{paused}, 图标颜色：{new_color}")

def open_script(icon, item):
    os.startfile(str(BASE_DIR / "main.py"))
    logger.info("打开 main.py")

def open_log(icon, item):
    os.startfile(str(LOG_PATH))
    logger.info("打开日志")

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
    
    interpreter = sys.executable
    logger.info(f"已使用 {interpreter} 启动")

    icon = pystray.Icon(
        "AutoLock",
        create_image("green"),  # 初始非暂停状态
        "工位自动锁屏",
        menu=pystray.Menu(
            item(
                "取消开机自启" if is_autostart_enabled() else "开机自启",
                toggle_autostart
            ),
            item("暂停" if not paused else "恢复", toggle_pause),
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
