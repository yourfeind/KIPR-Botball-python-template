#!/usr/bin/python3
import os, sys
sys.path.append("/usr/lib")
import _kipr as k

from functools import wraps
from dataclasses import dataclass
from typing import Callable, Self, ParamSpec, TypeVar, Concatenate
from enum import global_enum, Enum
import time


type Stanza = Callable[[], None]


class Dispatcher:
	stanzas: list[Stanza] = []
	queue: list[Stanza] = []

	def _matches(self, stanza: Stanza, variant: Stanza | str) -> bool:
		return not set([
			stanza, stanza.__name__
		]).isdisjoint([
			variant
		])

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
	
	def ending_on(self, anchor: Stanza) -> Self:
		for stanza in self.stanzas:
			if self._matches(anchor, stanza):
				self.queue.remove(stanza)
		return self

	def starting_from(self, anchor: Stanza) -> Self:
		remove = 0
		for stanza in self.stanzas:
			if not self._matches(anchor, stanza):
				self.queue.remove(stanza)
				remove += 1
		return self
	
	def except_stanza(self, *exceptions: Stanza) -> Self:
		for exception in list(exceptions):
			self.queue.remove(exception)
		return self
	
	def dispatch(self):
		get_time = lambda: time.perf_counter()

		d_start_time = get_time()
		for index, stanza in enumerate(self.queue):
			print(f"ran stanza {index}, \"{stanza.__name__}\" ", end="")
			
			s_start_time = get_time()
			stanza()
			s_end_time = get_time()

			print(f"and finished in {s_end_time - s_start_time:0.2f} seconds")
		d_end_time = get_time()

		print(f"dispatcher finished all {len(self.queue)} stanzas "
			  f"in {d_end_time - d_start_time:0.2f} seconds")


# NOT frivolous I () => new Promise()

custom_speed = lambda speed: speed

class Direction(Enum): pass
	

@global_enum
class Horizontal(Direction):  # ur supposed to uppercase consts but idc
	forward = lambda: 1 # default 1, use _at for custom VVV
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


type Condition = Callable[[], bool]

P = ParamSpec("P")

# strips repetitive arguments at the cost of -200% intuitiveness (worth it)
def expose_function(
		action_func: Callable[[type["WheelConfig"], float], None]
) -> Callable[[type["WheelConfig"], Direction, Condition], None]:
	
	@wraps(action_func)
	def action_wrapper(self: type["WheelConfig"], dir: Direction, condition: Condition) -> None:
		while True: # runs at least once if no condition
			action_func(self, dir.value())
			if not condition():
				break
	
	return action_wrapper


# leverage the OOP 
class WheelConfig: # bare minimum
	wheels: int = 2

	def __init__(self, *motors: Motor):
		assert len(motors) == self.wheels, f"expected {self.wheels} motors not {len(motors)}"
		self.motors = motors

	def coordinate(self, multiply: float, *units: float): 
		for index, motor in enumerate(self.motors):
			motor.set_velocity(units[index] * multiply)

	def _move_vert(self, t: float):
		pass

	def _move_hori(self, t: float): #overwritten by MecanumWheelConfig
		if self.wheels != 1242:
			raise ValueError("this robot doesn't support horizontal movement")
		
	@expose_function
	def move(self, t: float) -> None: # default 
		self._move_vert(t)

	def turn(self, t: float): 
		pass

	def _pivot_left(self, t: float):
		pass

	def _pivot_right(self, t: float):
		pass	

	@expose_function
	def pivot(self, vert: Vertical, hori: Horizontal, condition: Condition):
		if hori.value() < 0:
			self._pivot_left(vert, condition)
		elif hori.value() > 0:
			self._pivot_right(vert, condition)


class DoubleWheelConfig(WheelConfig):
	wheels = 2

	def _move_vert(self, t: float):
		self.coordinate(t,
			1, 1
		)
	
	@expose_function
	def rotate(self, t: float) -> None:
		self.coordinate(t,
			1, -1
		)


class QuadrupleWheelCondig(WheelConfig):
	wheels = 4

	def _move_vert(self, t: float):
		self.coordinate(t,
			1, 1,
			1, 1,
		)

	@expose_function
	def rotate(self, t: float):
		self.coordinate(t,
			1, -1,
			1, -1,
		)


class MecanumWheelConfig(QuadrupleWheelCondig):
	wheels = 4

	def _move_hori(self, t: float):
		self.coordinate(t,
			1, -1,
			-1, 1
		)

	def _diagonal_left(self, t: float):
		self.coordinate(t,
			1, 0,
			0, 1
		)
	
	def _diagonal_right(self, t: float):
		self.coordinate(t,
			0, 1,
			1, 0
		)


def until(condition: Condition) -> Condition:
	return lambda: not condition()


# returns a function that can be evaluated in a while loop
def for_time(duration: int) -> Condition:
	end_time = time.perf_counter() + duration / 1000
	return lambda: time.perf_counter() < end_time # true when under time


#wrapper to enforce speed and just make stuff readible
def at(speed: float) -> float:
	return max(0, min(speed, 1)) # hopefully can combine with direction later


def once() -> Condition:
	return lambda : False


def wait(time: int):
	k.msleep(time)


# specs !!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!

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

move_vert = expose_function(wheel_config._move_vert)
move_hori = expose_function(wheel_config._move_hori)

move: Callable

if type(wheel_config) is MecanumWheelConfig: # idk what else to do
	def combined_move(dir: Direction, condition: Condition):
		match dir:
			case Vertical():
				move_vert(dir, condition)
			case Horizontal():
				move_hori(dir, condition)
	move = combined_move
else:
	move = move_vert

move = wheel_config.move

turn = expose_function(wheel_config.turn)

pivot_left = expose_function(wheel_config.pivot_left)
pivot_right = expose_function(wheel_config.pivot_right)

# put complex actions here!!!!!!!!!!!!!!!!!!
# DONT put wheel specific actions here!!!!!!

def move_corrected(dir: Direction, condition: Condition):
	while condition():
		move(dir, once)
		if sees_left_tape():
			turn(left, for_time(200))
		if sees_right_tape():
			turn(right, for_time(200))


def main():
	"""
	Current Upgrades

	simpler syntax: action(dir,condition,speed)
	named direction: forward, backward
	> custom speed like forward and forward_at(0.5)
	time as condition: for_time(1000) => condition
	support for all robot types: WheelConfig
	named debug: dispatcher.queue
	> named parts => "stanzas"
	> timed tests
	performance: a LOT lighter than CommandChain + Appendage system
	2-axis pivot (horizontal/vertical)

	to do

	servo stuff (prob very easy)
	speed normalization? 1000 => 1250 and times
	somehow reduce argument repeat in custom actions?


	"""
	class Case(Enum):
		COMPETITION = 0
		PROTOTYPE = 1
		DEBUG = 2
		TEST_1 = 3
		TEST_2 = 4
		TEST_3 = 5

	# sayonara, magic numbers
	dispatcher = Dispatcher().discover_stanzas()
	match Case.TEST_1:
		case Case.COMPETITION:
			dispatcher.queue_all().starting_from(stanza_competition_setup)
		case Case.PROTOTYPE:
			dispatcher.queue_all().except_stanza(stanza_debug, stanza_competition_setup)
		case Case.DEBUG:
			dispatcher.queue_add(stanza_efjwowejfopnvreeaaaadddsasc)
		case Case.TEST_1:
			dispatcher.queue_add(stanza_competition_setup) # single out stanzas
		case Case.TEST_2: 
			pass #...
		case Case.TEST_3:
			dispatcher.queue_all()
		case _:
			raise ValueError("Dispatcher: invalid case (use the Case Enum)")
	dispatcher.dispatch()


# has to be explicitly "stanza" so it hides discovery from Dispatcher
def _stanza_example():
	# simple and stupid (?)
	# action(direction, condition, speed)
	move(forward, until(sees_tape)) 
	turn(left, for_time(1000))
	pivot(forward, right, for_time(4444))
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