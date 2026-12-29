class CodeGen(BaseVo):
    name: str
    code: str

    @field_serializer("code")
    def serialize_code(self, code: str, _info):
        _code = black.format_str(code, mode=black.FileMode())
        return isort.code(_code)