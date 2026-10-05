"""python -m app.export_schema > ../schema.sql"""
from sqlalchemy.schema import CreateTable
from sqlalchemy.dialects import mysql
from .core import Base
from . import models  # noqa
for t in Base.metadata.sorted_tables:
    print(str(CreateTable(t).compile(dialect=mysql.dialect())).strip() + ";\n")
