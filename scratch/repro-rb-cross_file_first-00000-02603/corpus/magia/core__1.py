class Output(Signal):
    """
    Representing an output signal.
    They are the starting points when we elaborate the module.
    It is used by both the module declaration and the module instance.
    """

    def __init__(
            self,
            name: str, width: int, signed: bool = False,
            owner_instance: Optional["Instance"] = None,
            **kwargs
    ):
        """
        I/O ports must have name and width well-defined by designers.
        """
        if name is None:
            raise ValueError("Output name is not set")
        if width == 0:
            raise ValueError("Output width is not set")
        super().__init__(name=name, width=width, signed=signed, **kwargs)
        self._config.signal_type = SignalType.OUTPUT
        self._config.owner_instance = owner_instance

    @property
    def net_name(self) -> str:
        """
        Net Name of I/O must be the same with the name, even they are within an IOBundle
        """
        return self.name

    def elaborate(self) -> str:
        """
        Elaborate the output signal in the module declaration.
        :return: output logic (signed) [...]PORT_NAME
        """
        port_decl = self.signal_decl().rstrip(";")
        return f"output {port_decl}"

    def copy(self, owner_instance: Optional["Instance"] = None, **kwargs) -> "Output":
        """
        Copy the output signal. Driver is discarded.
        I/O port can only be assigned to an instance, not a SignalBundle / IOBundle.
        :return: A new output signal with the same configuration.
        """
        return Output(
            name=self.name,
            width=len(self),
            signed=self.signed,
            description=self.description,
            owner_instance=owner_instance,
        )