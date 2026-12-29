class Conf(SQLModel, table=True):
    __tablename__ = "dfs_conf"
    id: int = Field(None, primary_key=True)
    db_uri: str = Field(..., description="数据库连接")

    @classmethod
    def get_db_uri_last_new(cls):
        """获取最新的db_url"""
        with Session(engine) as session:
            query = select(cls).order_by(cls.id.desc())
            latest_conf = session.exec(query).first()
            if latest_conf:
                return latest_conf.db_uri
            else:
                return None

    @classmethod
    def create(cls, uri) -> "Conf":
        with Session(engine) as session:
            obj = cls(db_uri=uri)
            session.add(obj)
            session.commit()
            session.refresh(obj)
            return obj

    @classmethod
    def get_last_uri_with_metadata(cls):
        uri = cls.get_db_uri_last_new()
        return uri, get_metadata_by_db_uri(uri)