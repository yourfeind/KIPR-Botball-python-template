#!/usr/bin/python3
import os, sys
sys.path.append("/usr/lib")
import _kipr as k

from abc import ABC, abstractmethod
from functools import wraps
from dataclasses import dataclass
from typing import Callable, Self, Sequence
from enum import global_enum, Enum
import time


type Stanza = Callable[[], None]


class Dispatcher:
    global_speed: float

    stanzas: list[Stanza] = []
    queue: list[Stanza] = []

    def discover_stanzas(self) -> Self:
        for name, method in globals().items():
            if name.startswith("stanza_"):
                self.stanzas.append(method)
        print(f"discovered {len(self.stanzas)} stanzas in total")
        return self

    def queue_add(self, stanza: Stanza) -> Self:
        self.queue.append(stanza)
        return self

    def queue_all(self) -> Self:
        self.queue.extend(self.stanzas)
        print(f"added all {len(self.stanzas)} stanzas to queue")
        return self

    def starting_from(self, anchor: Stanza) -> Self:
        remove = 0
        for stanza in self.stanzas:
            if not stanza is anchor:
                self.queue.remove(stanza)
                remove += 1
        return self

    def ending_on(self, anchor: Stanza) -> Self:
        for stanza in self.stanzas:
            if stanza is anchor:
                self.queue.remove(stanza)
        return self   

    def except_stanza(self, *exceptions: Stanza) -> Self:
        for exception in list(exceptions):
            self.queue.remove(exception)
        return self

    def dispatch(self, *, global_speed: float):
        self.global_speed = global_speed

        get_time = lambda: time.perf_counter()

        d_start_time = get_time()
        for index, stanza in enumerate(self.queue):
            print(f'ran stanza {index}, "{stanza.__name__}" ', end="")

            s_start_time = get_time()
            stanza()
            s_runtime = get_time() - s_start_time

            print(f"and finished in {s_runtime:0.2f} seconds")
        d_runtime = get_time() - d_start_time

        print(
            f"dispatcher finished all {len(self.queue)} stanzas "
            f"in {d_runtime:0.2f} seconds"
        )


# Stanza decorator for shenanigans
def run_at(*, speed: float):
    assert speed < 1.5, ValueError("Stanza running unnecessarily fast bruh")
    def stanza_decorator(stanza_func):
        @wraps
        def wrapper():
            old_global_speed = Dispatcher.global_speed
            Dispatcher.global_speed = speed
            stanza_func()
            Dispatcher.global_speed = old_global_speed
        return wrapper
    return stanza_decorator


# turn this into tuple??? omfg
# NOT frivolous I () => new Promise()

custom_speed = lambda speed: speed

class NewDir(Enum):
    forward =   (1, 0) # +-x = forward/back and +-y = right/left
    backward = (-1, 0)
    right =     (0, 1)
    left =     (0, -1)

class MixedDir(Enum):
    forward_right =   (1, 1) # x takes priority in naming
    forward_left =   (1, -1)
    backward_right = (-1, 1)
    backward_left = (-1, -1)

# Just for class comparison
class Direction(Enum):
    pass


@global_enum
class Horizontal(Direction):  # ur supposed to uppercase consts but idc
    forward = lambda: 1
    forward_at = lambda speed: custom_speed(speed)
    backward = lambda: -1
    backward_at = lambda speed: custom_speed(-speed)


@global_enum
class Vertical(Direction):
    right = lambda: 1
    right_at = lambda speed: custom_speed(speed)
    left = lambda: -1
    left_at = lambda speed: custom_speed(-speed)


@dataclass
class Component:
    port: int


@dataclass
class Motor(Component):
    speed: int

    def set_velocity(self, velocity: float = 1.0):
        velocity *= Dispatcher.global_speed
        k.mav(self.port, int(self.speed * velocity))


@dataclass
class Servo(Component):
    def set_position(self, position: int = 0):
        k.set_servo_position(self.port, position)


@dataclass
class Sensor(Component):
    threshold: int

    def is_above_threshold(self) -> bool:
        return k.analog(self.port) > self.threshold


type Coordinate = Sequence[int | float]


# leverage the OOP
class WheelConfig(ABC):
    wheels: int = 2

    def __init__(self, *motors: Motor):
        assert (
            len(motors) == self.wheels
        ), f"expected {self.wheels} motors not {len(motors)}"
        self.motors = motors

    def coordinate(self, multiply: float, units: Coordinate):
        for index, motor in enumerate(self.motors):
            motor.set_velocity(units[index] * multiply)

    @classmethod
    def pack_coordinates(cls, coordinate: Coordinate) -> SingleAxisAction:
        def action_wrapper(dir: Direction, condition: Condition = once) -> None:
            while True:  # runs at least once if no condition
                wheel_config.coordinate(dir.value(), coordinate)
                if not condition():
                    break

        return action_wrapper


class DoubleWheelConfig(WheelConfig):
    wheels = 2

    move_vert = [1, 1]

    turn = [1, -1]


class QuadrupleWheelCondig(WheelConfig):
    wheels = 4

    move_vert = [
        1, 1,
        1, 1,
    ]

    turn = [
        1, -1,
        1, -1,
    ]

    pivot_left = [
        0, 1,
        0, 1,
    ]

    pivot_right = [
        1, 0, 
        1, 0,
    ]


# theoretically inherits pivot attributes
class MecanumWheelConfig(QuadrupleWheelCondig):
    wheels = 4

    move_hori = [
        1, -1,
        -1, 1,
    ]

    diagonal_left = [
        0, 1,
        1, 0
    ]

    diagonal_right = [
        1, 0,
        0, 1
    ]


type Condition = Callable[[], bool] # function with no args and returns bool


def until(condition: Condition) -> Condition:
    return lambda: not condition()


# returns a function that can be evaluated simply in a while loop
def for_time(duration) -> Condition:
    duration *= Dispatcher.global_speed
    end_time = time.perf_counter() + duration / 1000
    return lambda: time.perf_counter() < end_time  # true when under time


once = lambda: False


def wait(time: int):
    k.msleep(time)


# specs !!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!

# its for spellcheck... 
type SingleAxisAction = Callable[[Direction, Condition], None]
type DoubleAxisAction = Callable[[Vertical, Horizontal, Condition], None]


# format them how you the wheels when facing parallel to le robot
wheel_config = MecanumWheelConfig(
    Motor(0, 1000), Motor(1, 1000),
    Motor(2, 1000), Motor(3, 1000)
)

light_sensor = Sensor(3, 2000)

left_tape = Sensor(0, 4000)
right_tape = Sensor(1, 4000)

sees_left_tape =  lambda: not left_tape.is_above_threshold()
sees_right_tape = lambda: not right_tape.is_above_threshold()
sees_tape =       lambda: sees_left_tape() or sees_right_tape()
sees_both_tape =  lambda: sees_left_tape() and sees_right_tape()

# put declartion ^^^^!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!


def expose_function(coordinate: Coordinate) -> SingleAxisAction:
    def action_wrapper(dir: Direction, condition: Condition = once) -> None:
        while True:  # runs at least once if no condition
            wheel_config.coordinate(dir.value(), coordinate)
            if not condition():
                break

    return action_wrapper


# expose low actions into global scope so other functions can use it
move_vert = expose_function(wheel_config.move_vert)
move_hori = expose_function(wheel_config.move_hori)

move: SingleAxisAction = move_vert

diagonal_left = expose_function(wheel_config.diagonal_left)
diagonal_right = expose_function(wheel_config.diagonal_right)

diagonal: DoubleAxisAction

if type(wheel_config) is MecanumWheelConfig:

    def combined_move(dir: Direction, condition: Condition = once):
        match dir:
            case Vertical():
                move_vert(dir, condition)
            case Horizontal():
                move_hori(dir, condition)

    move = combined_move

    def combined_diagonal(vert: Vertical, hori: Horizontal, condition: Condition = once):
        if hori.value() < 0:
            diagonal_left(vert, condition)
        elif hori.value() > 0:
            diagonal_right(vert, condition)

    diagonal = combined_diagonal

    # i could combine move into 8-direction but like
else:
    move = move_vert


turn = expose_function(wheel_config.turn)

pivot_left = expose_function(wheel_config.pivot_left)
pivot_right = expose_function(wheel_config.pivot_right)


def pivot(vert: Vertical, hori: Horizontal, condition: Condition):
    if hori.value() < 0:
        pivot_left(vert, condition)
    elif hori.value() > 0:
        pivot_right(vert, condition)


def move_corrected(dir: Direction, condition: Condition):
    while True:
        move(dir)

        if sees_left_tape():
            turn(left, for_time(200))
        if sees_right_tape():
            turn(right, for_time(200))

        if not condition():
            break


def main():
    """
    Current Upgrades

    simpler syntax: action(dir,condition)
    named direction: forward, backward, right, left
    > custom speed like forward and forward_at(0.5)
    time as condition: ..._for_time(1000) => condition()
    supports all robot types: 2, 4, or mecanum wheels
    better debug => dispatcher.queue_all()
    > better match case with named constants
    > named parts => "stanzas"
    > logs runtime duration
    > stanzas have @run_at() flag to customize run behavior
    2-axis pivot (horizontal/vertical)

    to do

    servo stuff (prob boring but ez)
    make base code a little more intutitive

    """
    # not making this an Enum bc its cleaner
    COMPETITION = 0
    PROTOTYPE = 1
    DEBUG = 2
    TEST_1 = 3
    TEST_2 = 4
    TEST_3 = 5

    d = Dispatcher().discover_stanzas()
    match TEST_1:

        case COMPETITION: d.queue_all().starting_from(stanza_competition_setup)
        case PROTOTYPE:   d.queue_all().except_stanza(stanza_debug, stanza_competition_setup)
        case DEBUG:       d.queue_add(stanza_efjwowejfopnvreeaaaadddsasc)
        case TEST_1:      d.queue_add(stanza_competition_setup)  # single out stanzas
        case TEST_2:      pass  # placehold
        case TEST_3:      d.queue_all()

        case _: raise ValueError("Dispatcher: invalid case (use the CONSTANTS)")
    # configure global dispatch behavior
    d.dispatch(global_speed=1.0)


# has to be explicitly starting withg "stanza" so this hides discovery from Dispatcher
@run_at(speed=0.5) # flag temporarily overrides Dispatch behavior just for this stanza
def _stanza_example():
    # simple and stupid (?)
    move(forward, until(sees_tape))
    turn(left_at(0.75), for_time(1000)) # custom speed scale
    pivot(forward_at(0.5), right, for_time(4444))
    # prob inherited from (class) Useless
    diagonal(forward, right, until(sees_right_tape))
    wait(1000)


def stanza_debug():
    move(left, for_time(1000))
    # move(forward, until(sees_tape))
    # turn(left, until(sees_right_tape))
    pass


def stanza_competition_setup():
    pass


def stanza_efjwowejfopnvreeaaaadddsasc():
    pass


main()
