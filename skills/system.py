import psutil


def stats():
    try:
        with open("/sys/class/thermal/thermal_zone0/temp") as f:
            temp = round(int(f.read()) / 1000, 1)
    except (OSError, ValueError):
        temp = 0.0
    with open("/proc/uptime") as f:
        seconds = int(float(f.read().split()[0]))
    days, rest = divmod(seconds, 86400)
    uptime = f"{rest // 3600}h {rest % 3600 // 60}m"
    return {
        "cpu_temp": temp,
        "cpu_usage": psutil.cpu_percent(),
        "memory_usage": psutil.virtual_memory().percent,
        "uptime": f"{days}d {uptime}" if days else uptime,
    }


def spoken_status():
    s = stats()
    return f"All systems running. {s['cpu_temp']:.0f} degrees, memory {s['memory_usage']:.0f} percent."
