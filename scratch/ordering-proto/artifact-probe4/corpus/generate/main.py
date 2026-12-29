def generate_code(table: Table, uri: str):
    return [
        {"name": "model.py", "code": GenerateEntity(table).render()},
        {"name": "router.py", "code": render_router(table.name)},
        {"name": "main.py", "code": render_main(table.name)},
        {"name": "db.py", "code": render_db(uri)},
    ]