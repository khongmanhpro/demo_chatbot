#!/bin/bash

echo "=========================================="
echo "Kiểm tra cấu hình .env và docker-compose.yml"
echo "=========================================="
echo ""

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

ERRORS=0
WARNINGS=0

# Check .env file exists
echo "1. Kiểm tra file .env..."
if [ -f ".env" ]; then
    echo -e "${GREEN}✓${NC} File .env tồn tại"
else
    echo -e "${RED}✗${NC} File .env không tồn tại"
    ERRORS=$((ERRORS + 1))
fi
echo ""

# Check required variables
echo "2. Kiểm tra các biến bắt buộc..."

# Check MODEL_DIR
if grep -q "^MODEL_DIR=" .env 2>/dev/null; then
    echo -e "${GREEN}✓${NC} MODEL_DIR đã cấu hình"
else
    echo -e "${YELLOW}⚠${NC} MODEL_DIR chưa cấu hình (có default: ./models)"
    WARNINGS=$((WARNINGS + 1))
fi

# Check SAVE_DIR
if grep -q "^SAVE_DIR=" .env 2>/dev/null; then
    echo -e "${GREEN}✓${NC} SAVE_DIR đã cấu hình"
else
    echo -e "${YELLOW}⚠${NC} SAVE_DIR chưa cấu hình (có default: ./saves)"
    WARNINGS=$((WARNINGS + 1))
fi

# Check Model Provider API Key (at least one)
HAS_MODEL_PROVIDER=false
if grep -q "^SILICONFLOW_API_KEY=" .env 2>/dev/null && ! grep -q "^SILICONFLOW_API_KEY=$" .env 2>/dev/null && ! grep -q "^SILICONFLOW_API_KEY= $" .env 2>/dev/null; then
    echo -e "${GREEN}✓${NC} SILICONFLOW_API_KEY đã cấu hình"
    HAS_MODEL_PROVIDER=true
fi
if grep -q "^OPENAI_API_KEY=" .env 2>/dev/null && ! grep -q "^OPENAI_API_KEY=$" .env 2>/dev/null && ! grep -q "^OPENAI_API_KEY= $" .env 2>/dev/null; then
    echo -e "${GREEN}✓${NC} OPENAI_API_KEY đã cấu hình"
    HAS_MODEL_PROVIDER=true
fi

if [ "$HAS_MODEL_PROVIDER" = false ]; then
    echo -e "${RED}✗${NC} Chưa có Model Provider API Key nào được cấu hình (BẮT BUỘC)"
    ERRORS=$((ERRORS + 1))
fi
echo ""

# Check Neo4j configuration
echo "3. Kiểm tra cấu hình Neo4j..."
if grep -q "^NEO4J_URI=" .env 2>/dev/null; then
    NEO4J_URI=$(grep "^NEO4J_URI=" .env | cut -d'=' -f2)
    if [[ "$NEO4J_URI" == *"YOUR_NEO4J_SERVER_IP"* ]] || [[ "$NEO4J_URI" == *"localhost"* ]] && ! grep -q "^#.*graph:" docker-compose.yml; then
        echo -e "${YELLOW}⚠${NC} NEO4J_URI có vẻ chưa được cấu hình đúng: $NEO4J_URI"
        WARNINGS=$((WARNINGS + 1))
    else
        echo -e "${GREEN}✓${NC} NEO4J_URI: $NEO4J_URI"
    fi
else
    echo -e "${YELLOW}⚠${NC} NEO4J_URI chưa cấu hình"
    WARNINGS=$((WARNINGS + 1))
fi

if grep -q "^NEO4J_USERNAME=" .env 2>/dev/null; then
    echo -e "${GREEN}✓${NC} NEO4J_USERNAME đã cấu hình"
else
    echo -e "${YELLOW}⚠${NC} NEO4J_USERNAME chưa cấu hình"
    WARNINGS=$((WARNINGS + 1))
fi

if grep -q "^NEO4J_PASSWORD=" .env 2>/dev/null; then
    PASSWORD=$(grep "^NEO4J_PASSWORD=" .env | cut -d'=' -f2)
    if [[ "$PASSWORD" == *"your_neo4j_password"* ]] || [[ "$PASSWORD" == *"0123456789"* ]]; then
        echo -e "${YELLOW}⚠${NC} NEO4J_PASSWORD có vẻ là giá trị mặc định, vui lòng kiểm tra"
        WARNINGS=$((WARNINGS + 1))
    else
        echo -e "${GREEN}✓${NC} NEO4J_PASSWORD đã cấu hình"
    fi
else
    echo -e "${YELLOW}⚠${NC} NEO4J_PASSWORD chưa cấu hình"
    WARNINGS=$((WARNINGS + 1))
fi
echo ""

# Check Milvus
echo "4. Kiểm tra cấu hình Milvus..."
if grep -q "^MILVUS_URI=" .env 2>/dev/null; then
    echo -e "${GREEN}✓${NC} MILVUS_URI đã cấu hình"
else
    echo -e "${YELLOW}⚠${NC} MILVUS_URI chưa cấu hình (có default trong docker-compose.yml)"
    WARNINGS=$((WARNINGS + 1))
fi
echo ""

# Check MinIO
echo "5. Kiểm tra cấu hình MinIO..."
if grep -q "^MINIO_URI=" .env 2>/dev/null; then
    echo -e "${GREEN}✓${NC} MINIO_URI đã cấu hình"
else
    echo -e "${YELLOW}⚠${NC} MINIO_URI chưa cấu hình (có default trong docker-compose.yml)"
    WARNINGS=$((WARNINGS + 1))
fi

if grep -q "^MINIO_ACCESS_KEY=" .env 2>/dev/null; then
    echo -e "${GREEN}✓${NC} MINIO_ACCESS_KEY đã cấu hình"
else
    echo -e "${YELLOW}⚠${NC} MINIO_ACCESS_KEY chưa cấu hình (có default: minioadmin)"
    WARNINGS=$((WARNINGS + 1))
fi

if grep -q "^MINIO_SECRET_KEY=" .env 2>/dev/null; then
    echo -e "${GREEN}✓${NC} MINIO_SECRET_KEY đã cấu hình"
else
    echo -e "${YELLOW}⚠${NC} MINIO_SECRET_KEY chưa cấu hình (có default: minioadmin)"
    WARNINGS=$((WARNINGS + 1))
fi
echo ""

# Check docker-compose.yml
echo "6. Kiểm tra docker-compose.yml..."

# Check if Neo4j service is commented (should be if using external)
if grep -q "^  # graph:" docker-compose.yml 2>/dev/null || grep -q "^  #.*graph:" docker-compose.yml 2>/dev/null; then
    echo -e "${GREEN}✓${NC} Neo4j service đã được tắt (sử dụng external)"
elif grep -q "^  graph:" docker-compose.yml 2>/dev/null; then
    echo -e "${YELLOW}⚠${NC} Neo4j service vẫn đang chạy trong Docker (nếu dùng external thì nên tắt)"
    WARNINGS=$((WARNINGS + 1))
fi

# Check if GPU services are commented
if grep -q "^  # mineru-vllm-server:" docker-compose.yml 2>/dev/null; then
    echo -e "${GREEN}✓${NC} GPU services (mineru, paddlex) đã được tắt"
else
    echo -e "${YELLOW}⚠${NC} GPU services vẫn có thể chạy (nếu không cần thì nên tắt)"
    WARNINGS=$((WARNINGS + 1))
fi

# Check required services
if grep -q "^  api:" docker-compose.yml 2>/dev/null; then
    echo -e "${GREEN}✓${NC} API service được cấu hình"
fi

if grep -q "^  web:" docker-compose.yml 2>/dev/null; then
    echo -e "${GREEN}✓${NC} Web service được cấu hình"
fi

if grep -q "^  milvus:" docker-compose.yml 2>/dev/null; then
    echo -e "${GREEN}✓${NC} Milvus service được cấu hình"
fi

if grep -q "^  minio:" docker-compose.yml 2>/dev/null; then
    echo -e "${GREEN}✓${NC} MinIO service được cấu hình"
fi

if grep -q "^  etcd:" docker-compose.yml 2>/dev/null; then
    echo -e "${GREEN}✓${NC} etcd service được cấu hình"
fi
echo ""

# Summary
echo "=========================================="
echo "TÓM TẮT"
echo "=========================================="
if [ $ERRORS -eq 0 ] && [ $WARNINGS -eq 0 ]; then
    echo -e "${GREEN}✓ Tất cả cấu hình đều OK!${NC}"
    echo ""
    echo "Bạn có thể khởi động dự án bằng:"
    echo "  docker compose up -d"
    exit 0
elif [ $ERRORS -eq 0 ]; then
    echo -e "${YELLOW}⚠ Có $WARNINGS cảnh báo nhưng có thể tiếp tục${NC}"
    echo ""
    echo "Bạn có thể khởi động dự án, nhưng nên kiểm tra các cảnh báo trên"
    exit 0
else
    echo -e "${RED}✗ Có $ERRORS lỗi cần sửa trước khi khởi động${NC}"
    echo ""
    echo "Vui lòng sửa các lỗi trên trước khi tiếp tục"
    exit 1
fi
