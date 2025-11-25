#!/usr/bin/env python3
"""
Test đơn giản import MySQL tools
"""

import sys

sys.path.insert(0, ".")

try:
    from src.agents.common.toolkits.mysql.tools import mysql_list_tables, mysql_describe_table, mysql_query

    print("✅ Import MySQL tools thành công")
    print(f"Danh sách tools: {[tool.name for tool in [mysql_list_tables, mysql_describe_table, mysql_query]]}")

    # Kiểm tra mô tả tool
    for tool in [mysql_list_tables, mysql_describe_table, mysql_query]:
        print(f"  - {tool.name}: {tool.description[:60]}...")

except Exception as e:
    print(f"❌ Import thất bại: {e}")
    import traceback

    traceback.print_exc()
