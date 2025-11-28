import ctypes
import time
import threading
from ping3 import ping
import pystray
from pystray import MenuItem as item
from PIL import Image, ImageDraw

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

def quit_app(icon, item):
    """退出程序"""
    global running
    running = False
    icon.stop()

def monitor():
    TIMEOUT_SEC = 15
    PHONE_IP = "192.168.1.127"

    while running:
        if not paused:
            idle_ms = get_idle_duration()
            delay = ping(PHONE_IP, timeout=1)

            print(f"空闲时间: {idle_ms} ms, 延迟: {delay}")

            if idle_ms > TIMEOUT_SEC * 1000 and delay is None:
                print("锁屏")
                ctypes.windll.user32.LockWorkStation()
        else:
            print("暂停中...")

        time.sleep(1)


def main():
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


if __name__ == "__main__":
    main()
