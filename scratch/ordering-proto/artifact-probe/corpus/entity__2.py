class DBConf(SQLModel):
    user: str
    password: str
    port: int
    host: str
    db: str

    def get_db_uri(self):
        return f"mysql+pymysql://{self.user}:{self.password}@{self.host}:{self.port}/{self.db}"

    def get_metadata(self):
        return get_metadata_by_db_uri(self.get_db_uri())