class NOPScaler:
    """
    Just like torch NOPScaler, but for numpy.
    """

    def __init__(self, axis: int, keepdims: bool = False):
        super().__init__()
        self.axis = axis
        self.keepdims = keepdims

    def __call__(
        self, data: np.ndarray, weights: np.ndarray
    ) -> Tuple[np.ndarray, np.ndarray]:
        scale = np.ones_like(data).mean(
            axis=self.axis,
            keepdims=self.keepdims,
        )
        return data, scale