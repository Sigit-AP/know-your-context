class RList(R[T]):
    data: List[T] = Field(default_factory=list)