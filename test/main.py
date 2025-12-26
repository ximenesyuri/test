def _format_expected(expected):
    if isinstance(expected, type) and issubclass(expected, Exception):
        return expected.__name__
    return expected


def _format_received(result, raised_exc):
    if raised_exc is not None:
        return f"{type(raised_exc).__name__}: {raised_exc}"
    if isinstance(result, type) and issubclass(result, Exception):
        return result.__name__
    return result


def _call_func(func, input):
    if input is None:
        return func()
    if isinstance(input, tuple):
        return func(*input)
    if isinstance(input, dict):
        return func(**input)
    return func(input)


def _run_single_core(func, input, expected):
    raised_exc = None
    try:
        result = _call_func(func, input)
    except Exception as e:
        result = e
        raised_exc = e

    if isinstance(expected, type) and issubclass(expected, Exception):
        if isinstance(result, BaseException):
            success = isinstance(result, expected)
        else:
            success = (result is expected)
    else:
        success = (result == expected)

    expected_disp = _format_expected(expected)
    received_disp = _format_received(result, raised_exc)

    return success, received_disp, expected_disp


class Bundle:
    def __init__(self, name=None):
        self.name = name
        self._cases = []

    def test(self, func=None, *, name=None, input=None, output=None):
        if func is None:
            def decorator(f):
                local_name = name or f"{f.__module__}.{f.__name__}"
                self._cases.append((local_name, f, input, output))
                return f
            return decorator

        if callable(func) and name is None and input is None and output is None:
            local_name = f"{func.__module__}.{func.__name__}"
            self._cases.append((local_name, func, None, None))
            return func

        local_name = name or f"{func.__module__}.{func.__name__}"
        self._cases.append((local_name, func, input, output))
        return func


class Test(Bundle):
    def __init__(self, prefix="tests"):
        super().__init__(name=prefix)
        self._bundles = []

    def include_bundle(self, bundle, prefix=None):
        effective_prefix = prefix or bundle.name or self.name or ""
        self._bundles.append((effective_prefix, bundle))

    def _run_single(self, func, input, expected):
        return _run_single_core(func, input, expected)

    def _run_bundle(self, bundle, prefix):
        all_ok = True
        total = 0
        success_count = 0

        for name_, func, input_val, expected in bundle._cases:
            success, received, expected_disp = self._run_single(
                func, input_val, expected
            )

            print(f"{prefix}: {name_}")

            if success:
                print("    ==> success")
                success_count += 1
            else:
                print("    ==> failure")
                print(f"        [expected] {expected_disp}")
                print(f"        [received] {received}")

            print("----------------------")

            all_ok = all_ok and success
            total += 1

        return all_ok, total, success_count


    def exec(self):
        all_ok = True
        grand_total = 0
        grand_success = 0

        if self._cases:
            ok, total, success_count = self._run_bundle(self, self.name or "")
            all_ok = all_ok and ok
            grand_total += total
            grand_success += success_count

        for prefix, bundle in self._bundles:
            ok, total, success_count = self._run_bundle(bundle, prefix)
            all_ok = all_ok and ok
            grand_total += total
            grand_success += success_count

        grand_failed = grand_total - grand_success

        print()
        print("----------------------")
        print(f"total: {grand_total}")
        print(f"successed: {grand_success}")
        print(f"failed: {grand_failed}")
        print("----------------------")

        return all_ok

class TestErr(Exception):
    pass

def test(*args, **kwargs):
    input_val = kwargs.pop("input", None)
    output_val = kwargs.pop("output", None)

    def _run_and_maybe_raise(f, in_val, out_val):
        success, received, expected_disp = _run_single_core(f, in_val, out_val)
        if not success:
            msg = (
                "A test has been failed:\n"
                f"  ==> {f.__name__}: failed\n"
                f"      [expected] {expected_disp}\n"
                f"      [received] {received}"
            )
            raise TestErr(msg)
        return f

    if "func" in kwargs:
        if args:
            raise TypeError("test() got unexpected positional arguments when 'func' is provided")
        func = kwargs.pop("func")
        if not callable(func):
            raise TypeError("test(func=...) requires 'func' to be callable")
        if kwargs:
            raise TypeError(f"test() got unexpected keyword arguments: {', '.join(kwargs.keys())}")
        return _run_and_maybe_raise(func, input_val, output_val)

    if args and callable(args[0]):
        func = args[0]
        remaining = args[1:]

        if remaining:
            if len(remaining) > 2:
                raise TypeError("test() accepts at most 3 positional arguments: func, input, output")
            if input_val is None and len(remaining) >= 1:
                input_val = remaining[0]
            if output_val is None and len(remaining) == 2:
                output_val = remaining[1]
            if kwargs:
                raise TypeError(f"test() got unexpected keyword arguments: {', '.join(kwargs.keys())}")
            return _run_and_maybe_raise(func, input_val, output_val)

        raise TypeError("Bare @test is not supported; use @test(input, output) or @test(input=..., output=...)")

    if len(args) > 2:
        raise TypeError("test() as decorator accepts at most 2 positional arguments: input, output")

    if len(args) >= 1 and input_val is None:
        input_val = args[0]
    if len(args) == 2 and output_val is None:
        output_val = args[1]

    if kwargs:
        raise TypeError(f"test() got unexpected keyword arguments: {', '.join(kwargs.keys())}")

    def decorator(f):
        return _run_and_maybe_raise(f, input_val, output_val)

    return decorator
