# main.py
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.database import engine, Base
from app.routers import persons, relationships

# 可选：若希望应用启动时自动建表（表已存在则忽略），可取消下面注释
# from app.models import Person, Relationship, FamilyClosure  # noqa: F401
# Base.metadata.create_all(bind=engine)

app = FastAPI(title="家族关系查询", description="人员与关系录入、查询与亲属查看")

# Jinja2 模板
templates_dir = Path(__file__).parent / "templates"
templates = Jinja2Templates(directory=str(templates_dir))
app.state.templates = templates

# 静态文件（可选）
static_dir = Path(__file__).parent / "static"
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

app.include_router(persons.router)
app.include_router(relationships.router)


@app.get("/health")
def health():
    return {"status": "ok"}
