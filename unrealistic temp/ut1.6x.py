#!/usr/bin/python3
import os, sys
sys.path.append("/usr/lib")
#import _kipr as k

import copy
import time
from dataclasses import dataclass
from enum import IntEnum, auto, global_enum
from abc import ABC, abstractmethod
from typing import Callable, Any

# ONLY NEEDED FOR PYLANCE
from typing import Self, TYPE_CHECKING


class Logger:
	show_debug : bool = False
	@classmethod
	def _log(cls, type: str, system: Any, message: str):
		print(f"{type}: {system.__class__.__name__}: {message}")
	@classmethod
	def debug(cls, system: Any, message: str):
		if cls.show_debug:
			cls._log("DEBUG", system, message)
	@classmethod
	def process(cls, system: Any, message: str):
		cls._log("PROCESS", system, message)
	@classmethod
	def diagnostic(cls, system: Any, message: str):
		cls._log("DIAGNOSTIC", system, message)


# Basic component classes


@dataclass
class Component:
	port: int


@dataclass
class Motor(Component):
	speed: int
	dir = 0

	def set_direction(self, dir: int):
		if self.dir == dir: 
			#print('skip')
			return
		#k.move_at_velocity(self.port, self.speed * dir) #this could possibly be Super Laggy
		self.dir = dir


@dataclass
class Servo(Component):
	def set_position(self, position: int):
		return
		#k.set_servo_position(self.port, position)


@dataclass
class Sensor(Component):
	threshold: int

	def is_above_threshold(self) -> bool:
		return True
		#return k.analog(self.port) > self.threshold


# Global keywords so no Direction.FORWARD nonsense
@global_enum
class Direction(IntEnum):
	FORWARD = auto()
	BACKWARD = auto()
	LEFT = auto()
	RIGHT = auto()


# ONLY NEEDED FOR PYLANCE
if TYPE_CHECKING:
	FORWARD = 1
	BACKWARD = 1
	LEFT = 2
	RIGHT = 3


@dataclass
class Coordinate:
	key: int
	key_reverse: int | None
	units: list[int]
	def expand(self) -> list[Self]:
		if self.key_reverse is None:
			return [self]
		else:
			return [
				type(self)(self.key, None, self.units),
				type(self)(self.key_reverse, None, [x * -1 for x in self.units])
			]		


class Verdict: pass # purely for reference
class Continue(Verdict): pass # allow next appendage
@dataclass
class Skip(Verdict): 
	value: int # skip next, usually for conditions
class Resume(Verdict): pass # stop skip
class Break(Verdict): pass # break whole cycle


class Appendage(ABC):
	@abstractmethod
	def execute(self) -> Verdict:
		pass


@dataclass
class ActionAppendage(Appendage):
	motors: list[Motor]
	coordinate: Coordinate

	def execute(self) -> Verdict:
		for index, motor in enumerate(self.motors):
			motor.set_direction(self.coordinate.units[index])
		return Continue()


@dataclass
class ConditionAppendage(Appendage):
	condition: Callable[[], bool]
	skip: int = 1

	def execute(self) -> Verdict:
		if self.condition():
			return Continue()
		return Skip(self.skip)


class ConditionEscapeAppendage(Appendage):
	def execute(self) -> Verdict:
		return Continue()


@dataclass
class RecursiveAppendage(Appendage):
	command: "CommandChain"

	def execute(self) -> Verdict:
		self.command()
		return Continue()


class KillAppendage(Appendage):
	def execute(self) -> Verdict:
		return Break()


class CommandChain:
	cycle_frequency = 100

	motors: list[Motor]

	def __init__(self):
		self.appendages: list[Appendage] = []
		self.runtime : float = 0.0
		self.cycles : int = 0

	def _circulate(self, appendage: Appendage):
		self.appendages.append(appendage)

	def coordinate(self, coordinate: Coordinate) -> Self:
		self._circulate(ActionAppendage(self.motors, coordinate))
		return self
	
	def run(self, command: Self) -> Self:
		self._circulate(RecursiveAppendage(command))
		return self
	
	def kill(self) -> Self:
		self._circulate(KillAppendage())
		return self
	
	def when(self, condition: Callable[[], bool]) -> Self:
		self._circulate(ConditionAppendage(condition))
		return self
	
	def then(self) -> Self:
		self._circulate(ConditionEscapeAppendage())
		return self

	def kill_if(self, condition: Callable[[], bool]) -> Self:
		self.when(condition)
		self._circulate(KillAppendage())
		self.then()
		return self

	def until(self, condition: Callable[[], bool]) -> Self:
		self.kill_if(condition)
		return self

	def for_time(self, time: int) -> Self:
		self.kill_if(lambda: self.runtime > time)
		return self

	def verify_lifecycle(self):
		appendages = iter(self.appendages)
		has_kill = False
		valid_conditions = True
		for app in appendages:
			Logger.debug(self, f'verifying {app.__class__.__name__}')
			app_type = type(app)

			if app_type is ConditionAppendage:
				if valid_conditions:
					Logger.debug(self, "encountered condition appendage")
					valid_conditions = False
					continue
				else: 
					raise ValueError("CommandChain Error: nested conditions are not supported yet")
			
			if app_type is ConditionEscapeAppendage:
				if valid_conditions:
					raise ValueError("")
				else:
					Logger.debug(self, "resolved condition appendage")
					valid_conditions = True
		
			if app_type is KillAppendage:
				has_kill = True
		
		if not has_kill:
			Logger.debug(self, "added kill safeguard on indefinite command line")
			self.kill() # guarentees that the command line will stop

		if valid_conditions:
			Logger.debug(self, "VERIFIED LIFECYLE SUCCESSFULLY")
			return
		else:
			raise ValueError(
				"CommandChain Error: .when (CondiitonAppendage) is not closed with a "
				".then (ConditionEscapeAppendage)"
			)
	
	def run_cycle(self) -> bool:
		appendages = iter(self.appendages)
		for appendage in appendages:
			verdict = appendage.execute()
			#Logger.debug(self, f"{appendage.__class__.__name__} verdict {verdict.__class__.__name__}")
			match verdict:
				case Skip():
					for i in range(verdict.value):
						skipped = next(appendages) #consumes the next
						#Logger.debug(self, f"{skipped.__class__.__name__} was skipped")
				case Break():
					return False
		return True

	def initiate_lifecycle(self) -> Self:
		self.runtime = 0
		self.cycles = 0

		start_time = time.perf_counter()

		alive = True

		tick_process_time = 0
		print(f"appendages {self.appendages}")
		while alive:
			tick_start = time.perf_counter()
			Logger.debug(self, f"running cycle {self.cycles}")
			alive = self.run_cycle()

			self.runtime += self.cycle_frequency
			self.cycles += 1

			tick_end = time.perf_counter()
			tick_time = tick_end - tick_start
			print(f'tick took {(tick_time * 1000)} ms')
			tick_process_time += tick_time
			if alive:
				#k.msleep(max(self.cycle_frequency - int(tick_time / 1000), 0))
				time.sleep(max(self.cycle_frequency - int(tick_time * 1000), 0) / 1000)
				#time.sleep(self.cycle_frequency / 1000)
		print(f"lifecycle process calculation took a total of {(tick_process_time * 1000)} ms")
		Logger.debug(self, "CYCLE BROKEN")

		end_time = time.perf_counter()
		self.runtime = end_time - start_time
		print(f"total time {self.runtime} s")

		return self

	def request_lifecycle(self) -> Self:
		if self.runtime == 0:
			self.verify_lifecycle()
			return self.initiate_lifecycle()
		return self

	def get_runtime(self) -> float:
		return self.request_lifecycle().runtime
	
	def get_cycles(self) -> int:
		return self.request_lifecycle().cycles
	
	def __call__(self): 
		self.request_lifecycle()

	def __del__(self):
		self.request_lifecycle()


class WheelConfig:
	def __init__(self, wheels: int, **coords: list[Coordinate]):
		self.wheels = wheels
		self.coords = coords

	def extend(self, **coords: list[Coordinate]) -> Self:
		self_copy = copy.deepcopy(self)
		self_copy.coords = self_copy.coords | coords
		return self_copy

	def register_motors(self, *motors: Motor):
		assert len(motors) == self.wheels
		CommandChain.motors = list(motors)

		for action_name, coordinates in self.coords.items():

			for coordinate in coordinates:
				Action.coordinates[action_name] = coordinate.expand()


class Dispatcher:
	stanzas: list[Callable[[], None]] = []
	queue: list[Callable[[], None]] = []

	def discover_stanzas(self):
		for name, method in globals().items():
			if name.startswith("stanza_"):
				self.stanzas.append(method)
		Logger.process(self, f"discovered {len(self.stanzas)} stanzas in total")

	def _matches(self, stanza, variant) -> bool:
		return not set([
			stanza, stanza.__name__
		]).isdisjoint([
			variant
		])
	
	def queue_add(self, stanza):
		self.queue += stanza

	def queue_all(self) -> Self:
		self.queue.extend(self.stanzas)
		Logger.process(self, f"added {len(self.stanzas)} stanzas to queue")
		return self
	
	def ending_on(self, anchor_stanza):
		for stanza in self.stanzas:
			if self._matches(anchor_stanza, stanza):
				self.queue.remove(stanza)

	def starting_from(self, anchor_stanza):
		for stanza in self.stanzas:
			if not self._matches(anchor_stanza, stanza):
				self.queue.remove(stanza)
	
	def except_stanza(self, *exceptions) -> Self:
		for exception in list(exceptions):
			self.queue.remove(exception)
		return self
	
	def dispatch(self):
		get_time = lambda: time.perf_counter()

		d_start_time = get_time()
		for index, stanza in enumerate(self.queue):
			Logger.process(self, f"running stanza {index}, \"{stanza.__name__}\" ")
			
			s_start_time = get_time()
			stanza()
			s_end_time = get_time()

			Logger.process(self, f"finished stanza {index}, \"{stanza.__name__}\" "
				  f"in {s_end_time - s_start_time:0.2f} seconds")
		d_end_time = get_time()

		Logger.process(self, f"dispatcher finished all {len(self.queue)} stanzas "
			  f"in {d_end_time - d_start_time:0.2f} seconds")


class Action:
	coordinates: dict[str, list[Coordinate]] = {}

	def __init__(self, name: str):
		self.name = name

	def __call__(self, dir: int) -> CommandChain:
		return CommandChain().coordinate(self.coordinates[self.name][dir])


DOUBLE_WHEEL_CONFIG = WheelConfig(2,
	move=[
		Coordinate(
			FORWARD, BACKWARD,
			[1, 1]
		)
	],
	rotate=[
		Coordinate(
			RIGHT, LEFT,
			[1, -1]
		)
	]
)

QUADRUPLE_WHEEL_CONFIG = WheelConfig(4,
	move=[
		Coordinate(
			FORWARD, BACKWARD,
			[1, 1,
			1, 1,]
		)
	],
	rotate=[
		Coordinate(
			RIGHT, LEFT,
			[1, -1,
			1, -1]
		)
	]
)

MECANUM_WHEEL_CONFIG = QUADRUPLE_WHEEL_CONFIG.extend(
	move=[
		Coordinate(
			RIGHT, LEFT,
			[1, -1,
			-1, 1]
		)
	]
)

# Actual setup here

QUADRUPLE_WHEEL_CONFIG.register_motors(
	Motor(0, 1000), Motor(1, 1000),
	Motor(2, 1000), Motor(3, 1000)
)

move = Action('move')
rotate = Action('rotate')

left_tape = Sensor(0, 1000)
right_tape = Sensor(1, 1000)
light = Sensor(2, 1000)

# wrapper to make sure it calls and doesn't evaluate on the stop
sees_left_tape = 	lambda: left_tape.is_above_threshold()
sees_right_tape = 	lambda: right_tape.is_above_threshold()
sees_tape = 		lambda: sees_left_tape() or sees_right_tape()
sees_both_tape = 	lambda: sees_left_tape() and sees_right_tape()

sees_light = lambda: light.is_above_threshold()

# define custom functions with foundational ones
stall = lambda: CommandChain().coordinate(Coordinate(0, None, [0,0,0,0]))

# VERY powerful command system
# embedded actions are not called yet bc it only builds its Appendages
move_corrected = lambda dir: (
	move(dir).when(sees_left_tape).run(rotate(LEFT).for_time(100)).then()
			 .when(sees_right_tape).run(rotate(RIGHT).for_time(100)).then()
)


def main():
	Logger.show_debug = False # excessive printing actually slows it down

	CommandChain.cycle_frequency = 500 # update rate in ms

	class D(IntEnum):
		COMPETITION = auto()
		PROTOTYPE = auto()
		DEBUG = auto()
		TEST_1 = auto()
		TEST_2 = auto()
		TEST_3 = auto()

	dispatcher = Dispatcher()
	dispatcher.discover_stanzas()
	match D.TEST_1:
		case D.COMPETITION:
			dispatcher.queue_all().starting_from(stanza_competition_setup)
		case D.PROTOTYPE:
			dispatcher.queue_all().except_stanza(stanza_debug, stanza_competition_setup)
		case D.DEBUG:
			dispatcher.queue_add(stanza_debug)
		case D.TEST_1:
			dispatcher.queue_all()
		case D.TEST_2: 
			pass #...
		case _:
			raise ValueError("Dispatcher: invalid case")
	dispatcher.dispatch() 


# only methods explicitly starting with "stanza" will be dispatched
def _stanza_example():
	# This system uses method chaining
	# Action and Appendages will run in the order they're placed
	# Examples here
	move(FORWARD)
	rotate(LEFT).until(sees_right_tape)
	move(FORWARD).for_time(1000)
	move(LEFT).until(sees_both_tape)
	stall().for_time(1000)

	# # Multiple endings can be appended to act as a failsafe
	# move_corrected(FORWARD).until(sees_both_tape).for_time(5000)
	# # Might be useful
	# if move_corrected(LEFT).until(sees_tape).for_time(1000).get_runtime() < 100:
	# 	pass
	"""
	tl: i had to cut my losses and settle for single explicit endings because
	either i had to add () => move(FORWARD).for_time(1000)()
	or rely on garbage collection or multithreading, which just didnt work
	"""


# Test functions here
def stanza_debug():
	# you can modify default settings
	CommandChain.cycle_frequency = 100


	print('move 1s')
	move(FORWARD).for_time(1000)
	print('move 1s')
	move(FORWARD).for_time(1000)
	print('move 1s')
	move(FORWARD).for_time(1000)

	
	# print(
	# 	f"runtime = "
	# 	f"{
	# 		CommandChain( # or for specific instances
	# 			#debug=True,
	# 			#cycle_frequency=100
	# 		)
	# 		.coordinate(Coordinate(0, None, [1,1,1,1]))
	# 		.for_time(3000)
	# 		.get_runtime():.2f}"
	# )


def stanza_competition_setup():
	#stall().for_time(1000)
	# blah blah wait for light
	pass


main()
