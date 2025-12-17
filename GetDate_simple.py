import requests
import yaml
import csv
import os
import time

def load_config():
    """读取 config.yaml 配置"""
    with open('config.yaml', 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)

def load_sensors():
    """读取 sensors.yaml 中的 ID 列表"""
    with open('sensors.yaml', 'r', encoding='utf-8') as f:
        data = yaml.safe_load(f)
        return data.get('ids', [])

def download_single_sensor(monitor_id, config, session):
    """下载单个传感器的所有历史数据"""
    
    # 提取配置
    url = config['api']['url']
    page_size = config['request']['page_size']
    timeout = config['api']['timeout']
    out_dir = config['output']['directory']
    verbose = config['output']['verbose']

    # 构造文件名: bms_data_downloads/sensor_1750165026.csv
    filename = os.path.join(out_dir, f"sensor_{monitor_id}.csv")
    
    print(f"\n🚀 [开始任务] 传感器 ID: {monitor_id}")

    # 准备写入 CSV
    try:
        with open(filename, mode='w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            # 写入表头 
            header = ["页码", "时间 (moment)", "传感器ID (monitor)", "数值 (value)", "原始值 (rawValue)"]
            writer.writerow(header)

            current_page = 1
            total_pages = 1
            total_count = 0

            while current_page <= total_pages:
                # 构造入参 
                payload = {
                    "monitor": monitor_id,
                    "startTime": "",
                    "endTime": "",
                    "pageNum": current_page,
                    "pageSize": page_size
                }

                # 发送请求 
                response = session.post(url, json=payload, headers={"Content-Type": "application/json"}, timeout=timeout)

                if response.status_code == 200:
                    result = response.json()
                    if result.get("code") == 0: # 
                        data_block = result.get("data", {})
                        records = data_block.get("records", [])

                        # 第一页时更新总页数
                        if current_page == 1:
                            total_pages = data_block.get("pages", 1) # 
                            total_items = data_block.get("total", 0)
                            if verbose:
                                print(f"   📊 发现 {total_items} 条数据，共 {total_pages} 页。")

                        if records:
                            for item in records:
                                row = [
                                    current_page,
                                    item.get("moment"),
                                    item.get("monitor"),
                                    item.get("value"),
                                    item.get("rawValue")
                                ]
                                writer.writerow(row)
                                total_count += 1
                            
                            # 打印进度
                            if verbose and (current_page % 5 == 0 or current_page == total_pages):
                                print(f"   ⏳ 进度: {current_page}/{total_pages} 页 (已存 {total_count} 条)")
                        else:
                            # 正常情况下不应进入这里，除非 total_pages 计算有误或最后一页为空
                            break
                        
                        current_page += 1
                    else:
                        print(f"   ❌ 业务错误: {result.get('msg')}")
                        break
                else:
                    print(f"   ❌ HTTP 请求失败: {response.status_code}")
                    break
            
            print(f"   ✅ 完成！已保存至: {filename}")

    except Exception as e:
        print(f"   ❌ 处理传感器 {monitor_id} 时发生异常: {e}")

def main():
    # 1. 加载配置
    try:
        config = load_config()
        sensors = load_sensors()
    except FileNotFoundError as e:
        print(f"❌ 错误: 找不到配置文件: {e}")
        return

    # 2. 创建保存目录
    out_dir = config['output']['directory']
    if not os.path.exists(out_dir):
        os.makedirs(out_dir)
        print(f"📂 创建目录: {out_dir}")

    print(f"📋 读取到 {len(sensors)} 个传感器 ID，准备开始批量下载...")
    print(f"⚙️  每页大小: {config['request']['page_size']}")

    # 3. 创建 Session (复用连接，提高批量请求速度)
    with requests.Session() as session:
        # 4. 遍历列表下载
        for sensor_id in sensors:
            download_single_sensor(sensor_id, config, session)
            # 简单的防抖动，避免瞬间请求过于密集
            time.sleep(0.1)

    print("\n🎉 所有任务全部完成！")

if __name__ == "__main__":
    main()