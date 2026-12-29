class R(BaseModel, Generic[T]):
    code: int = 20000
    msg: str = "ok"
    data: Optional[T] = None

    @classmethod
    def success(cls, **kwargs):
        return cls(**kwargs)

    @classmethod
    def error(cls, msg):
        return cls(code=40000, msg=msg)