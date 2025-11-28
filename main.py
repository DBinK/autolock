import ctypes
import time
from ping3 import ping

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
    millis = ctypes.windll.kernel32.GetTickCount() - last_input_info.dwTime
    return millis


if __name__ == "__main__":

    TIMEOUT_SEC = 15  # 锁屏超时秒数
    PHONE_IP = "192.168.1.127"

    while True:
        idle_ms = get_idle_duration()
        delay = ping(PHONE_IP, timeout=1)

        print(f"空闲时间：{idle_ms} ms), 延迟：{delay} ms")

        if idle_ms > TIMEOUT_SEC * 1000 and delay is None:
            print(f"锁屏, idle_ms: {idle_ms}, ping: {delay}")
            ctypes.windll.user32.LockWorkStation()

        time.sleep(1)

