
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from pydantic import BaseModel, ValidationError

from src.utils.exceptions import (
    YuxiException,
    ValidationException,
    InvalidInputError,
    ResourceNotFoundError,
)
from server.utils.error_handlers import register_error_handlers

# Create a test app
app = FastAPI()
register_error_handlers(app)

# Define test endpoints
@app.get("/error/yuxi")
async def raise_yuxi_error():
    raise YuxiException(
        message="Custom Yuxi error",
        code="TEST_ERROR",
        details={"foo": "bar"},
        status_code=400
    )

@app.get("/error/validation")
async def raise_validation_error():
    raise InvalidInputError(
        field="username",
        value="invalid_value",
        reason="Invalid format"
    )



@app.get("/error/not_found")
async def raise_not_found_error():
    raise ResourceNotFoundError(
        resource_type="User",
        resource_id="123"
    )

@app.get("/error/http")
async def raise_http_error():
    raise HTTPException(status_code=418, detail="I'm a teapot")

@app.get("/error/generic")
async def raise_generic_error():
    raise ValueError("Something went wrong")

class Item(BaseModel):
    name: str
    price: float

@app.post("/error/pydantic")
async def create_item(item: Item):
    return item

# Create test client
client = TestClient(app, raise_server_exceptions=False)


def test_api_error_handling():
    print("🧪 Testing API Error Handling...\n")
    
    tests_passed = 0
    tests_failed = 0
    
    # Test 1: YuxiException
    print("1. Testing YuxiException...")
    response = client.get("/error/yuxi")
    data = response.json()
    
    if (response.status_code == 400 and 
        data["error"]["code"] == "TEST_ERROR" and 
        data["error"]["message"] == "Custom Yuxi error"):
        print("   ✅ YuxiException handled correctly!")
        tests_passed += 1
    else:
        print(f"   ❌ Failed: {response.status_code} - {data}")
        tests_failed += 1
        
    # Test 2: ValidationException
    print("\n2. Testing ValidationException...")
    response = client.get("/error/validation")
    data = response.json()
    
    if (response.status_code == 400 and 
        data["error"]["code"] == "INVALID_INPUT" and 
        "field" in data["error"]["details"]):
        print("   ✅ ValidationException handled correctly!")
        tests_passed += 1
    else:
        print(f"   ❌ Failed: {response.status_code} - {data}")
        tests_failed += 1
        
    # Test 3: ResourceNotFoundError
    print("\n3. Testing ResourceNotFoundError...")
    response = client.get("/error/not_found")
    data = response.json()
    
    if (response.status_code == 404 and 
        data["error"]["code"] == "RESOURCE_NOT_FOUND"):
        print("   ✅ ResourceNotFoundError handled correctly!")
        tests_passed += 1
    else:
        print(f"   ❌ Failed: {response.status_code} - {data}")
        tests_failed += 1
        
    # Test 4: HTTPException
    print("\n4. Testing HTTPException...")
    response = client.get("/error/http")
    data = response.json()
    
    if (response.status_code == 418 and 
        data["error"]["code"] == "HTTP_418" and
        data["error"]["message"] == "I'm a teapot"):
        print("   ✅ HTTPException handled correctly!")
        tests_passed += 1
    else:
        print(f"   ❌ Failed: {response.status_code} - {data}")
        tests_failed += 1
        
    # Test 5: Generic Exception
    print("\n5. Testing Generic Exception...")
    response = client.get("/error/generic")
    data = response.json()
    
    if (response.status_code == 500 and 
        data["error"]["code"] == "INTERNAL_SERVER_ERROR"):
        print("   ✅ Generic Exception handled correctly!")
        tests_passed += 1
    else:
        print(f"   ❌ Failed: {response.status_code} - {data}")
        tests_failed += 1
        
    # Test 6: Pydantic Validation Error
    print("\n6. Testing Pydantic Validation Error...")
    response = client.post("/error/pydantic", json={"name": "foo", "price": "invalid"})
    data = response.json()
    
    if (response.status_code == 422 and 
        data["error"]["code"] == "VALIDATION_ERROR"):
        print("   ✅ Pydantic Validation Error handled correctly!")
        tests_passed += 1
    else:
        print(f"   ❌ Failed: {response.status_code} - {data}")
        tests_failed += 1
        
    # Summary
    print("\n" + "="*60)
    print(f"📊 Test Results:")
    print(f"   ✅ Passed: {tests_passed}")
    print(f"   ❌ Failed: {tests_failed}")
    print(f"   📈 Success Rate: {tests_passed/(tests_passed+tests_failed)*100:.1f}%")
    print("="*60)
    
    if tests_failed == 0:
        print("\n🎉 All tests passed! API error handling is working!")
        return 0
    else:
        print(f"\n⚠️  {tests_failed} test(s) failed!")
        return 1

if __name__ == "__main__":
    test_api_error_handling()
