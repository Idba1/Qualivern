from fastapi import FastAPI

# M01 remains a design contract. No handlers, database startup or docs routes yet.
app = FastAPI(title="Qualivern", openapi_url=None)
