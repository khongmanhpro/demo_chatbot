import asyncio
import time

import aiohttp


async def make_request(session: aiohttp.ClientSession, request_id: int) -> dict:
    """Gửi một request đơn lẻ đến API"""
    url = "http://localhost:5000/chat/call"
    payload = {"query": "Viết một thuật toán bubble sort", "meta": {}}

    start_time = time.time()
    print(f"Request {request_id} thời gian bắt đầu: {time.strftime('%H:%M:%S', time.localtime(start_time))}")
    try:
        async with session.post(url, json=payload) as response:
            result = await response.json()
            print(f"Request {request_id} kết quả: {result}")
            end_time = time.time()
            duration = end_time - start_time
            print(
                f"Request {request_id} thời gian hoàn thành: "
                f"{time.strftime('%H:%M:%S', time.localtime(end_time))} "
                f"(Thời gian: {duration:.2f} giây)"
            )
            return {
                "request_id": request_id,
                "status": response.status,
                "time": duration,
                "start_time": start_time,
                "end_time": end_time,
                "success": True,
            }
    except Exception as e:
        end_time = time.time()
        duration = end_time - start_time
        print(
            f"Request {request_id} thời gian thất bại: "
            f"{time.strftime('%H:%M:%S', time.localtime(end_time))} "
            f"(Thời gian: {duration:.2f} giây)"
        )
        return {
            "request_id": request_id,
            "status": None,
            "time": duration,
            "start_time": start_time,
            "end_time": end_time,
            "success": False,
            "error": str(e),
        }


async def run_concurrent_test(num_requests: int = 10) -> list[dict]:
    """Chạy test concurrent"""
    async with aiohttp.ClientSession() as session:
        tasks = [make_request(session, i) for i in range(num_requests)]
        return await asyncio.gather(*tasks)


def analyze_results(results: list[dict]) -> None:
    """Phân tích và in kết quả test"""
    total_requests = len(results)
    successful_requests = sum(1 for r in results if r["success"])
    failed_requests = total_requests - successful_requests

    response_times = [r["time"] for r in results if r["success"]]
    if response_times:
        avg_time = sum(response_times) / len(response_times)
        max_time = max(response_times)
        min_time = min(response_times)
    else:
        avg_time = max_time = min_time = 0

    print("\n=== Kết quả test concurrent ===")
    print(f"Tổng số request: {total_requests}")
    print(f"Request thành công: {successful_requests}")
    print(f"Request thất bại: {failed_requests}")
    print(f"Thời gian phản hồi trung bình: {avg_time:.2f} giây")
    print(f"Thời gian phản hồi dài nhất: {max_time:.2f} giây")
    print(f"Thời gian phản hồi ngắn nhất: {min_time:.2f} giây")

    if failed_requests > 0:
        print("\nCác request thất bại:")
        for result in results:
            if not result["success"]:
                print(f"Request ID {result['request_id']}: {result.get('error', 'Lỗi không xác định')}")

    # Thêm phân tích timeline request
    print("\n=== Phân tích timeline request ===")
    sorted_results = sorted(results, key=lambda x: x["start_time"])
    test_start_time = sorted_results[0]["start_time"]
    test_end_time = sorted_results[-1]["end_time"]
    print(f"Thời gian bắt đầu test: {time.strftime('%H:%M:%S', time.localtime(test_start_time))}")
    print(f"Thời gian kết thúc test: {time.strftime('%H:%M:%S', time.localtime(test_end_time))}")

    print("\nChi tiết timeline:")
    print("Request ID  Thời gian bắt đầu  Thời gian kết thúc  Thời gian(giây)  Số request chồng chéo")
    active_requests = []

    for result in sorted_results:
        # Tính số request đang active tại thời điểm hiện tại
        start_time = result["start_time"]
        end_time = result["end_time"]

        # Dọn dẹp các request đã hoàn thành
        active_requests = [t for t in active_requests if t > start_time]
        active_requests.append(end_time)

        print(
            f"{result['request_id']:^11} "
            f"{time.strftime('%H:%M:%S', time.localtime(start_time)):^18} "
            f"{time.strftime('%H:%M:%S', time.localtime(end_time)):^18} "
            f"{result['time']:^16.2f}  {len(active_requests):^20}"
        )

    # Tính số concurrent tối đa
    max_concurrent = 0
    timeline = []
    for r in results:
        timeline.append((r["start_time"], 1))
        timeline.append((r["end_time"], -1))

    timeline.sort(key=lambda x: x[0])
    current_concurrent = 0
    for _, change in timeline:
        current_concurrent += change
        max_concurrent = max(max_concurrent, current_concurrent)

    print(f"\nSố request concurrent tối đa: {max_concurrent}")


if __name__ == "__main__":
    NUM_REQUESTS = 100  # Thiết lập số request concurrent

    print(f"Bắt đầu chạy test với {NUM_REQUESTS} request concurrent...")
    results = asyncio.run(run_concurrent_test(NUM_REQUESTS))
    analyze_results(results)
