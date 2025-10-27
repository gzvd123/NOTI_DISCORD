import discord
import asyncio
import json
import os  # << THÊM THƯ VIỆN NÀY
from datetime import datetime, time, timezone

intents = discord.Intents.default()
intents.messages = True
client = discord.Client(intents=intents)

# Biến toàn cục để lưu config và trạng thái
config = {}
last_sent_times = {}

def load_config_from_env():
    """
    Tải cấu hình từ Biến Môi Trường (Environment Variables).
    """
    global config
    print("Đang tải cấu hình từ Biến Môi Trường...")
    
    # Lấy TOKEN và CHANNEL_ID
    token = os.environ.get('TOKEN')
    channel_id_str = os.environ.get('CHANNEL_ID')
    
    # Lấy chuỗi JSON của các tác vụ
    tasks_json_str = os.environ.get('TASKS_JSON')

    if not token or not channel_id_str or not tasks_json_str:
        print("LỖI: Thiếu một trong các biến môi trường: TOKEN, CHANNEL_ID, TASKS_JSON")
        return False

    try:
        # Chuyển đổi chuỗi JSON thành danh sách Python
        tasks_list = json.loads(tasks_json_str)
        
        config = {
            "token": token,
            "channel_id": int(channel_id_str),
            "tasks": tasks_list
        }
        print("Tải cấu hình từ Biến Môi Trường thành công!")
        return True
    except json.JSONDecodeError:
        print(f"LỖI: TASKS_JSON có định dạng JSON không hợp lệ. Hãy kiểm tra lại chuỗi JSON của bạn.")
        return False
    except Exception as e:
        print(f"Lỗi khi tải config: {e}")
        return False

def build_embed(embed_data):
    """Xây dựng đối tượng discord.Embed từ dữ liệu JSON"""
    if not embed_data:
        return None
    color_hex = embed_data.get("color", "#FFFFFF")
    color_int = int(color_hex.lstrip('#'), 16)
    embed = discord.Embed(
        title=embed_data.get("title", ""),
        description=embed_data.get("description", ""),
        color=color_int
    )
    if "image_url" in embed_data:
        embed.set_image(url=embed_data["image_url"])
    if "thumbnail_url" in embed_data:
        embed.set_thumbnail(url=embed_data["thumbnail_url"])
    if "footer_text" in embed_data:
        embed.set_footer(text=embed_data["footer_text"])
    for field in embed_data.get("fields", []):
        embed.add_field(
            name=field.get("name", "N/A"),
            value=field.get("value", "N/A"),
            inline=field.get("inline", False)
        )
    return embed

async def send_announcement(task):
    """Gửi một thông báo dựa trên cấu hình tác vụ"""
    try:
        channel_id = config.get("channel_id")
        channel = client.get_channel(channel_id)
        if not channel:
            print(f"Lỗi: Không tìm thấy kênh với ID {channel_id}")
            return
        content = task.get("content", "")
        embed = build_embed(task.get("embed"))
        await channel.send(content=content, embed=embed)
        print(f"Đã gửi thông báo thành công: {task['name']}")
    except discord.errors.Forbidden:
        print(f"Lỗi: Bot không có quyền gửi tin nhắn trong kênh {channel_id}")
    except Exception as e:
        print(f"Lỗi khi gửi thông báo '{task['name']}': {e}")

# BỎ HOÀN TOÀN HÀM config_reloader() VÌ RENDER SẼ TỰ ĐỘNG RESTART KHI ENV THAY ĐỔI

async def scheduler_loop():
    """Vòng lặp chính kiểm tra lịch và gửi tin nhắn"""
    global last_sent_times
    await client.wait_until_ready()
    print("Scheduler Loop đã sẵn sàng.")
    
    while not client.is_closed():
        try:
            now_utc = datetime.now(timezone.utc)
            
            # Đảm bảo config đã được tải
            if not config.get("tasks"):
                print("Chưa có config, đang chờ...")
                await asyncio.sleep(10)
                continue

            for task in config.get("tasks", []):
                if not task.get("enabled", False):
                    continue
                task_name = task["name"]
                task_type = task["type"]

                if task_type == "immediate":
                    if task_name not in last_sent_times:
                        print(f"Phát hiện tác vụ gửi ngay: {task_name}")
                        await send_announcement(task)
                        last_sent_times[task_name] = now_utc
                
                elif task_type == "weekly":
                    try:
                        scheduled_weekday = int(task["weekday"])
                        scheduled_time_utc = datetime.strptime(task["time_utc"], "%H:%M").time()
                    except (ValueError, KeyError):
                        print(f"Lỗi cấu hình thời gian cho tác vụ: {task_name}")
                        continue

                    if (now_utc.weekday() == scheduled_weekday and 
                        now_utc.hour == scheduled_time_utc.hour and 
                        now_utc.minute == scheduled_time_utc.minute):
                        
                        last_sent = last_sent_times.get(task_name)
                        if last_sent is None or (now_utc - last_sent).days >= 1:
                            print(f"Đến giờ gửi tác vụ hàng tuần: {task_name}")
                            await send_announcement(task)
                            last_sent_times[task_name] = now_utc
                        
        except Exception as e:
            print(f"Lỗi trong vòng lặp scheduler: {e}")
        
        # Kiểm tra lịch mỗi 10 giây
        await asyncio.sleep(10)


@client.event
async def on_ready():
    print(f'Bot đã đăng nhập với tên {client.user}')
    print("--------------------")
    client.loop.create_task(scheduler_loop())

def main():
    """Hàm chính để tải config và chạy bot"""
    if not load_config_from_env():
        print("Không thể bắt đầu. Vui lòng kiểm tra Biến Môi Trường trên Render.")
        return

    token = config.get("token")
    try:
        client.run(token)
    except discord.errors.LoginFailure:
        print("LỖI: Token bot không hợp lệ. Viy lòng kiểm tra Biến Môi Trường 'TOKEN'.")
    except Exception as e:
        print(f"Lỗi khi chạy bot: {e}")

if __name__ == "__main__":
    main()