from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="API Calculator")

# Модель данных для запроса
class CalculateRequest(BaseModel):
    a: float
    b: float
    operation: str  # add, subtract, multiply, divide

@app.post("/calculate")
def calculate(req: CalculateRequest):
    if req.operation == 'add':
        return {"result": req.a + req.b}
    elif req.operation == 'subtract':
        return {"result": req.a - req.b}
    elif req.operation == 'multiply':
        return {"result": req.a * req.b}
    elif req.operation == 'divide':
        if req.b == 0:
            raise HTTPException(status_code=400, detail="Деление на ноль невозможно")
        return {"result": req.a / req.b}
    else:
        raise HTTPException(status_code=400, detail="Неверная операция. Используйте: add, subtract, multiply, divide")