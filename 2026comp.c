#include <kipr/wombat.h>

// this is a base robot template

// MOTORS ---------------------------------------------------------

struct Motor 
{
    int port;
    int velocity; // Sync motor velocities by modifying instances below
};

void setMotorVelocity(struct Motor m, int modifier)
{
    mav(m.port, m.velocity * modifier);
}

struct Motor motorFrontLeft  = { 2, 1000 };
struct Motor motorFrontRight = { 3, 1000 };
struct Motor motorBackLeft   = { 1, 1000 };
struct Motor motorBackRight  = { 0, 1000 };

// SERVOS --------------------------------------------------------

struct Servo 
{
	int port;
};

void setServoPosition(struct Servo s, int pos) // 0/2047 = up/down
{
    set_servo_position(s.port, pos);
} 

struct Servo servoArm = { 0 };

// SENSORS --------------------------------------------------------

struct Sensor {
	int port;
    int threshold; //may be above or below.
};

int isSensorAboveThreshold(struct Sensor s) 
{
    return analog(s.port) > s.threshold;
}

struct Sensor lightSensor = { 0, 2800 };
struct Sensor groundSensorLeft = { 1, 2000 };
struct Sensor groundSensorRight = { 2, 2000 };
struct Sensor distanceSensor = { 3, 2250 };

// FUNCTIONS 1!!!!

// SENSOR CONDITIONS -----------------------------------------------

int seesTapeLeft(void) // at least one
{
	return isSensorAboveThreshold(groundSensorLeft);
}

int seesTapeRight(void) // at least one
{
	return isSensorAboveThreshold(groundSensorRight);
}

int bothSeesTape(void)
{
	return isSensorAboveThreshold(groundSensorLeft) ||
           isSensorAboveThreshold(groundSensorRight);
}

int seesWall(void)
{
	return isSensorAboveThreshold(distanceSensor);
}

typedef int (*conditionFunction)(void);

// MOVE ---------------------------------------------------------

// base move functions

void moveRobot(int dir) // -1,0,1 = back, stop, forward
{
	setMotorVelocity(motorFrontLeft, dir);
    setMotorVelocity(motorFrontRight, dir);
    setMotorVelocity(motorBackLeft, dir);
    setMotorVelocity(motorBackRight, dir);
}

void rotateRobot(int dir)
{
    setMotorVelocity(motorFrontLeft, dir);
    setMotorVelocity(motorFrontRight, -dir);
    setMotorVelocity(motorBackLeft, dir);
    setMotorVelocity(motorBackRight, -dir);
}

// higher move funcctionss

// basic move

void moveTime(int dir, int time)
{
	moveRobot(dir);
    msleep(time);
    moveRobot(0);
}

void moveUntil(int dir, conditionFunction condition)
{
	while (!condition()) // means repeat until condition is true
    {
    	moveRobot(dir);
    }
    moveRobot(0);
}

// rotate

void rotateTime(int dir, int time) 
{	
    rotateRobot(dir);
    msleep(time);
    rotateRobot(0);
}

void rotateUntil(int dir, conditionFunction condition)
{
    while (!condition())
    {
        rotateRobot(dir);
    }
    rotateRobot(0);
}

// corrected

void moveCorrected(int dir)
{
    moveRobot(1);
    if (seesTapeLeft())
    {
        rotateTime(-1, 10);
    }
    else if (seesTapeRight()) 
    {
        rotateTime(1, 10);
    }
}

void moveCorrectedTime(int dir, int time)
{
	for (int i = 0; i <= time; i++)
    {
    	moveCorrected(dir);
        msleep(1); //Changing this value doesnt effect speed unless >1
        printf("%5d",i);
    }
    moveRobot(0);
}

void moveCorrectedUntil(int dir, conditionFunction condition)
{
	while (!condition())
    {
    	moveCorrected(dir);
    }
    moveRobot(0);
}

// SERVO

void setArmPosition(int pos)
{
	setServoPosition(servoArm, pos);
}

// MAIN FUNCTIONS ----------------------------------

void run();

void waitUntilLight()
{
    while(!isSensorAboveThreshold(lightSensor)) {}
}

int main()
{
    enable_servo(servoArm.port);
    //test individual functions easily (make sure to put break)
    switch(2)
    {
        case 0: // Run this in the competition
            waitUntilLight();
            shut_down_in(120);
            run();
            break;
        case 1: // do NOT run this in the competition
            run();
            break;
        case 2:
            moveTime(1, 1000);
            break;
        case 3:
			moveUntil(1, seesWall);
            break;
        default:
            break;
    }
    return 0;
}

void run()
{
     
}