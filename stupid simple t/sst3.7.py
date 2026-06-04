#!/usr/bin/python3
import os, sys
sys.path.append("/usr/lib")
import _kipr as k

import copy
import time
from dataclasses import dataclass
from enum import Enum, auto, global_enum
from abc import ABC, abstractmethod
from typing import Callable, Any
from functools import wraps

# ONLY NEEDED FOR PYLANCE
from typing import Self, TYPE_CHECKING


"""
Current Upgrades (?)

simpler syntax: action(dir,condition)
> named direction: forward, backward, right, left
> custom speed like forward and forward_at(0.5)
> time as condition: ..._for_time(1000) => condition()

supports all robot types: 2, 4, or mecanum wheels (at the cost of intuitivity)
> 2-axis pivot (horizontal/vertical)

better debug => dispatcher.queue_all()
> better match case with named constants
> named parts => "stanzas"
> logs runtime duration
> stanzas have @run_at(speed) flag to customize run behavior

other misc changes (servo methods)

to do

make base code a little more intutitive (hard)

"""

global_speed = 1.0

type Stanza = Callable[[], None]
type Condition = Callable[[], bool] # function with no args and returns bool
type Coordinate = tuple[int | float]

# stanza decorator (see more below)
def run_at(*, speed: float):
	assert 0 < speed < 1.5, ValueError("impossible speed bub")
	def stanza_decorator(stanza_func: Stanza):
		@wraps
		def wrapper():
			old_global_speed = global_speed
			global_speed = speed
			stanza_func()
			global_speed = old_global_speed
		return wrapper
	return stanza_decorator


class Dispatcher:
	speed: float = 1.0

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
		del self.stanzas[:self.stanzas.index(stanza)] # all before (start:stop slicing)
		return self

	def ending_on(self, anchor: Stanza) -> Self:
		del self.stanzas[self.stanzas.index(stanza) + 1]
		return self   

	def except_stanza(self, *exceptions: Stanza) -> Self:
		for exception in list(exceptions):
			self.queue.remove(exception)
		return self

	def dispatch(self, *, speed: float):
		self.speed = speed

		get_time = lambda: time.perf_counter()

		d_start_time = get_time()
		for index, stanza in enumerate(self.queue):
			print(f'ran stanza {index}, "{stanza.__name__}" ', end="")

			s_start_time = get_time()
			run_at(self.speed)(stanza)
			s_runtime = get_time() - s_start_time

			print(f"and finished in {s_runtime:0.2f} seconds")
		d_runtime = get_time() - d_start_time

		print(
			f"dispatcher finished all {len(self.queue)} stanzas "
			f"in {d_runtime:0.2f} seconds"
		)


# NOT frivolous I () => new Promise()

custom_speed = lambda speed: speed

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

# PHYSICAL COMPONENTS------------------------------

@dataclass
class Component:
	port: int


@dataclass
class Motor(Component):
	speed: int

	def __post_init__(self):
		assert 0 <= self.port <= 3, ValueError("invalid motor port")

	def set_velocity(self, velocity: float):
		k.mav(self.port, int(self.speed * velocity * global_speed))


@dataclass
class Servo(Component):
	def __post_init__(self):
		assert 0 <= self.port <= 3, ValueError("invalid servo port") 
		k.enable_servo(self.port)

	def get_position(self) -> int:
		return k.get_servo_position(self.port)

	def set_position(self, position: int):
		k.set_servo_position(self.port, max(0, min(position, 2048)))
	
	def step(self, change: int):
		self.set_position(self.get_position() + change)


@dataclass
class Sensor(Component):
	threshold: int

	def __post_init__(self):
		assert 0 <= self.port <= 3, ValueError("invalid sensor port")

	def is_above_threshold(self) -> bool:
		return k.analog(self.port) > self.threshold	


class Action(ABC):
	pass


once = lambda: False


# "linear" in that it goes -1 or 1, not just straight
class LinearAction(Action):
	motors: list[Motor]
	coords: Coordinate

	def __init__(self, **coords: Coordinate):
		self.coords = coords

	def coordinate(self, dir: int):
		for index, unit in enumerate(self.coords):
			self.motors[index].set_velocity(unit * dir)

	def __call__(self, dir: Direction, condition: Condition = once):
		while True:
			self.coordinate(dir.value())
			if not condition():
				break


@dataclass(kw_only=True) # keyword args, makes instanitation easier to read
class CompoundAction(Action):
	vertical_action: LinearAction
	horizontal_action: LinearAction

	def __call__(self, dir: Direction, condition: Condition = once):
		if dir is Vertical:
			vertical_action(dir, condition)
		if dir is Horizontal:
			horizontal_action(dir, condition)


@dataclass(kw_only=True)
class SymmetricalAction(Action):
	left_action: LinearAction
	right_action: LinearAction # right now its a little complicated to flip coordinates 

	def __call__(self, vert: Vertical, hori: Horizontal, condition: Condition = once):
		if hori.value() < 0:
			self.left_action(vert, condition)
		elif hori.value() > 0:
			self.right_action(vert, condition)


@dataclass
class WheelConfig:
	wheels: int
	motors: tuple[Motor]

	def __post_init__(self):
		assert len(self.motors) == self.wheels, f"expected {self.wheels} motors not {len(motors)}"

	def register_motors(self):
		return
		Action.motors = list(motors)

	move: Action
	turn: Action


# MAKE SURE CONFIG DIRECTIONS ARE POSITIVE (FORWARD/RIGHT)

class DoubleWheelConfig(WheelConfig):
	wheels = 2

	move = LinearAction(1, 1)
	turn = LinearAction(1, -1)


class QuadrupleWheelCondig(WheelConfig):
	wheels = 4

	move = SingleAxisAction(
		1, 1,
		1, 1,
	),
	turn = SingleAxisAction(
		1, -1,
		1, -1,
	)


# leverage the OOP
class MecanumWheelConfig(QuadrupleWheelCondig):
	move = CompoundAction(
		vertical_action=SingleAxisAction(
			1, 1,
			1, 1,
		),
		horizontal_action=SingleAxisAction(
			1, -1,
			-1, 1,
		)
	)
	diagonal = SymmetricalAction(
		left_action=SingleAxisAction(
			0, 1,
			1, 0
		),
		right_action=SingleAxisAction(
			1, 0
			0, 1
		)
	)


#conditions

def until(condition: Condition) -> Condition:
	return lambda: not condition()


# returns a function that can be evaluated simply in a while loop
def for_time(duration) -> Condition:
	end_time = time.perf_counter() + (duration * global_speed) / 1000
	return lambda: time.perf_counter() < end_time  # true when under time


def wait(time: int):
	k.msleep(time / global_speed) # 0.5 = half speed so double time


# ACTUAL SETUP HERE!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!


WHEEL_CONFIG = MecanumWheelConfig(
	Motor(0, 1000), Motor(1, 1000),
	Motor(2, 1000), Motor(3, 1000)
)

move = WHEEL_CONFIG.move
turn = WHEEL_CONFIG.turn
pivot = WHEEL_CONFIG.pivot

left_tape = Sensor(0, 1000)
right_tape = Sensor(1, 1000)
light = Sensor(2, 1000)

# wrapper to make sure it calls and doesn't evaluate on the spot
sees_left_tape = 	lambda: left_tape.is_above_threshold()
sees_right_tape = 	lambda: right_tape.is_above_threshold()
sees_tape = 		lambda: sees_left_tape() or sees_right_tape()
sees_both_tape = 	lambda: sees_left_tape() and sees_right_tape()
sees_no_tape =      lambda: not sees_tape()

sees_light = lambda: light.is_above_threshold()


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
	# mandatory to use enum when using match case which is bruh
	class C(Enum):
		COMPETITION = 0
		PROTOTYPE = 1
		DEBUG_0 = 2
		DEBUG_1 = 3
		DEBUG_2 = 4
		DEBUG_3 = 5

	d = Dispatcher().discover_stanzas()
	match C.DEBUG_0:

		case C.COMPETITION: d.queue_all().starting_from(stanza_competition_setup)
		case C.PROTOTYPE:   d.queue_all().except_stanza(stanza_debug, stanza_competition_setup)
		case C.DEBUG_0:     d.queue_all().starting_from(stanza_efjwowejfopnvreeaaaadddsasc)
		case C.DEBUG_1:     d.queue_add(stanza_competition_setup)
		case C.DEBUG_2:     move(forward, until_sees_both_tape)
		case C.DEBUG_3:     d.queue_all()

		case _: raise ValueError("Dispatcher: invalid case (use the CONSTANTS)")
	
	d.dispatch(global_speed=1.0) # more settings are be possible if needed


# has to be explicitly starting withg "stanza" so this hides discovery from Dispatcher
@run_at(speed=0.5) # flag temporarily overrides Dispatch behavior just for this stanza
def examples():
	# Base actions run immediately if no condition is given
	move(forward)
	move(right) # Mecanum handles both axis
	# Speed can be controlled by adding _at(float)
	turn(left_at(0.75))
	# Conditions are always placed at the end
	pivot(forward_at(0.5), right, until(sees_no_tape))

	wait(1000)


def stanza_debug():
	move(forward, for_time(1000))
	# move(forward, until(sees_tape))
	# turn(left, until(sees_right_tape))
	pass


def stanza_competition_setup():
	pass


def stanza_efjwowejfopnvreeaaaadddsasc():
	pass


main()
