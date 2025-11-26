from typing import Any, Optional
from langchain_core.tools import tool
from src.agents.common import get_buildin_tools
from src.agents.common.subagents import calc_agent_tool
from src.services.fiss_api import fiss_service

@tool
async def lookup_policy_tool(phone: Optional[str] = None) -> str:
    """
    Tra cứu thông tin hợp đồng bảo hiểm (đơn hàng) của khách hàng.
    Sử dụng khi khách hàng hỏi về: hợp đồng của tôi, hạn bảo hiểm, trạng thái đơn hàng.
    
    Args:
        phone: Số điện thoại khách hàng (nếu có).
    """
    try:
        orders = await fiss_service.get_orders(phone=phone)
        if not orders:
            return "Không tìm thấy hợp đồng nào."
        
        result = "Danh sách hợp đồng:\n"
        for order in orders:
            # Format thông tin cơ bản
            status = order.get("status", "unknown")
            code = order.get("code", "N/A")
            product = order.get("orderItem", {}).get("name", "Sản phẩm không xác định")
            expiry = order.get("estRenewalDate", "N/A")
            result += f"- Mã HĐ: {code} | Sản phẩm: {product} | Trạng thái: {status} | Hết hạn: {expiry}\n"
            
        return result
    except Exception as e:
        return f"Lỗi khi tra cứu hợp đồng: {str(e)}"

@tool
async def lookup_customer_tool(search: str) -> str:
    """
    Tra cứu thông tin khách hàng trên hệ thống.
    Sử dụng khi cần xác thực khách hàng hoặc tìm kiếm thông tin cá nhân.
    
    Args:
        search: Tên hoặc số điện thoại hoặc email cần tìm.
    """
    try:
        customers = await fiss_service.get_customers(search=search)
        if not customers:
            return "Không tìm thấy khách hàng nào."
            
        result = "Kết quả tìm kiếm:\n"
        for cus in customers:
            name = cus.get("fullName", "N/A")
            phone = cus.get("phone", "N/A")
            email = cus.get("email", "N/A")
            result += f"- Tên: {name} | SĐT: {phone} | Email: {email}\n"
            
        return result
    except Exception as e:
        return f"Lỗi khi tra cứu khách hàng: {str(e)}"

def get_tools() -> list[Any]:
    """Lấy tất cả các công cụ có thể chạy"""
    tools = get_buildin_tools()
    tools.append(calc_agent_tool)
    tools.append(lookup_policy_tool)
    tools.append(lookup_customer_tool)
    return tools
