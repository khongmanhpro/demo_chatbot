import os
import httpx
from typing import Optional, Dict, Any, List
from src.utils import logger

class FISSService:
    """Service để tương tác với FISS API"""
    
    def __init__(self):
        self.base_url = os.getenv("FISS_API_BASE_URL", "https://apidev.fiss.com.vn")
        self.access_token = os.getenv("FISS_ACCESS_TOKEN")
        
        # Cảnh báo nếu không có token
        if not self.access_token:
            logger.warning(
                "⚠️ FISS_ACCESS_TOKEN chưa được cấu hình trong .env! "
                "Các tool lookup_policy_tool và lookup_customer_tool sẽ không hoạt động."
            )
        
        # Chỉ tạo headers nếu có token
        self.headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
            "x-api-version": "2.1.3" # Required by FISS API
        }
        self.timeout = 10.0

    async def get_orders(self, phone: Optional[str] = None, limit: int = 5) -> List[Dict[str, Any]]:
        """
        Lấy danh sách hợp đồng/đơn hàng.
        
        Args:
            phone: Số điện thoại khách hàng (optional filtering)
            limit: Số lượng đơn hàng tối đa
        """
        # Kiểm tra token trước khi gọi API
        if not self.access_token:
            return []
        
        url = f"{self.base_url}/orders"
        params = {"limit": limit}
        if phone:
            params["search"] = phone # Giả định API hỗ trợ search param

        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(url, headers=self.headers, params=params, timeout=self.timeout)
                response.raise_for_status()
                data = response.json()
                
                # Xử lý response trả về (thường là { "orders": [...] } hoặc [...])
                if isinstance(data, dict) and "orders" in data:
                    return data["orders"]
                elif isinstance(data, list):
                    return data
                return []
                
            except httpx.HTTPStatusError as e:
                logger.error(f"FISS API Error (Orders): {e.response.text}")
                return []
            except Exception as e:
                logger.error(f"FISS API Connection Error: {e}")
                return []

    async def get_customers(self, search: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Tra cứu thông tin khách hàng.
        """
        # Kiểm tra token trước khi gọi API
        if not self.access_token:
            return []
        
        url = f"{self.base_url}/customers"
        params = {}
        if search:
            params["search"] = search

        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(url, headers=self.headers, params=params, timeout=self.timeout)
                response.raise_for_status()
                data = response.json()
                
                if isinstance(data, dict) and "customers" in data:
                    return data["customers"]
                elif isinstance(data, list):
                    return data
                return []
            except Exception as e:
                logger.error(f"FISS API Error (Customers): {e}")
                return []

# Singleton instance
fiss_service = FISSService()
