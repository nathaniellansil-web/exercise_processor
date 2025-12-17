#include "BLEDevice.h"
#include <micro_ros_arduino.h>
#include <stdio.h>
#include <rcl/rcl.h>
#include <rcl/error_handling.h>
#include <rclc/rclc.h>
#include <rclc/executor.h>
#include <std_msgs/msg/float32.h>

// ------------------- UUIDs ---------------------
static BLEUUID HR_SERVICE_UUID("0000180d-0000-1000-8000-00805f9b34fb");
static BLEUUID HR_CHAR_UUID((uint16_t)0x2A37);

static BLEUUID POWER_SERVICE_UUID("00001818-0000-1000-8000-00805f9b34fb");
static BLEUUID POWER_CHAR_UUID((uint16_t)0x2A63);

// ------------------- Flags ---------------------
static bool hr_found = false;
static bool power_found = false;

static bool hr_connected = false;
static bool power_connected = false;

// ------------------- BLE Objects ----------------
static BLERemoteCharacteristic* hr_char;
static BLERemoteCharacteristic* power_char;

static BLEAdvertisedDevice* hr_device = nullptr;
static BLEAdvertisedDevice* power_device = nullptr;

// ------------------- NOTIFY CALLBACKS ----------------

// Define global variables for hr and power

volatile int bpm = 0;
volatile int current_power = 0;

// Heart Rate Notify
void hrNotifyCallback(
BLERemoteCharacteristic* chr,
uint8_t* data,
size_t length,
bool isNotify)
{
if (length >= 2) {
uint8_t flags = data[0];
bool is16bit = flags & 0x01;

    int bpm;
    if (is16bit)
        bpm = data[1] | (data[2] << 8);
    else
        bpm = data[1];

    Serial.print("Heart Rate: ");
    Serial.print(bpm);
    Serial.println(" bpm");
}

}

// Power Meter Notify
void powerNotifyCallback(
BLERemoteCharacteristic* chr,
uint8_t* data,
size_t length,
bool isNotify)
{
if (length >= 4) {
    delay(500);
    uint16_t current_power = data[2] | (data[3] << 8);
    Serial.print("Power: ");
    Serial.print(current_power);
    Serial.println(" W");
}
}

// ------------------- CONNECT FUNCTIONS ----------------

bool connectHR() {
Serial.println("Connecting to HRM-Dual...");
BLEClient* client = BLEDevice::createClient();


client->connect(hr_device);
client->setMTU(200);

BLERemoteService* service = client->getService(HR_SERVICE_UUID);
if (!service) return false;

hr_char = service->getCharacteristic(HR_CHAR_UUID);
if (!hr_char) return false;

hr_char->registerForNotify(hrNotifyCallback);

uint8_t onPacket[] = {0x01, 0x00};
hr_char->getDescriptor(BLEUUID((uint16_t)0x2902))->writeValue(onPacket, 2, true);

hr_connected = true;
Serial.println("HR Connected!");
return true;


}

bool connectPower() {
Serial.println("Connecting to 4iiii Power Meter...");
BLEClient* client = BLEDevice::createClient();


client->connect(power_device);
client->setMTU(200);

BLERemoteService* service = client->getService(POWER_SERVICE_UUID);
if (!service) return false;

power_char = service->getCharacteristic(POWER_CHAR_UUID);
if (!power_char) return false;

power_char->registerForNotify(powerNotifyCallback);

uint8_t onPacket[] = {0x01, 0x00};
power_char->getDescriptor(BLEUUID((uint16_t)0x2902))->writeValue(onPacket, 2, true);

power_connected = true;
Serial.println("Power Meter Connected!");
return true;


}

// ------------------- SCAN CALLBACK ----------------

class ScanCallbacks : public BLEAdvertisedDeviceCallbacks {
void onResult(BLEAdvertisedDevice device) {


    // Find Garmin HRM-Dual
    if (!hr_found && device.haveServiceUUID() && device.isAdvertisingService(HR_SERVICE_UUID)) {
        Serial.println("Found HRM-Dual!");
        hr_device = new BLEAdvertisedDevice(device);
        hr_found = true;
    }

    // Find 4iiii Power Meter
    if (!power_found && device.haveServiceUUID() && device.isAdvertisingService(POWER_SERVICE_UUID)) {
        Serial.println("Found 4iiii Power Meter!");
        power_device = new BLEAdvertisedDevice(device);
        power_found = true;
    }

    if (hr_found && power_found) {
        BLEDevice::getScan()->stop();
    }
}


};


// ------------------- CO2 Sensor -------------

#include <Arduino.h>
#include <SensirionI2cScd30.h>
#include <Wire.h>

// macro definitions
// make sure that we use the proper definition of NO_ERROR
#ifdef NO_ERROR
#undef NO_ERROR
#endif
#define NO_ERROR 0

SensirionI2cScd30 sensor;

static char errorMessage[64];
static int16_t error;

// -------- INIT VARIABLES + TOPICS -----------

float current_time = 0;

rcl_publisher_t power;
rcl_publisher_t hrm;
rcl_publisher_t co2;
rcl_publisher_t temp;
rcl_publisher_t rh;
rcl_publisher_t exercise_time;

rclc_executor_t executor;
rclc_support_t support;
rcl_allocator_t allocator;
rcl_node_t node;

std_msgs__msg__Float32 msg_pwer;
std_msgs__msg__Float32 msg_hrm;
std_msgs__msg__Float32 msg_co2;
std_msgs__msg__Float32 msg_temp;
std_msgs__msg__Float32 msg_rh;
std_msgs__msg__Float32 msg_time;

const char * topic1 = "Power";
const char * topic2 = "HeartRate";
const char * topic3 = "CO2";
const char * topic4 = "Temperature";
const char * topic5 = "Rel_Humid";
const char * topic6 = "Timer";


// ------------------- SETUP ----------------

void setup() {
    Serial.begin(115200);
    BLEDevice::init("");


    BLEScan* scan = BLEDevice::getScan();
    scan->setAdvertisedDeviceCallbacks(new ScanCallbacks());
    scan->setActiveScan(true);
    scan->start(10, false);

    Serial.println("Scanning...");

    Wire.begin();
    sensor.begin(Wire, SCD30_I2C_ADDR_61);

    sensor.stopPeriodicMeasurement();
    sensor.softReset();
    delay(2000);
    uint8_t major = 0;
    uint8_t minor = 0;
    error = sensor.readFirmwareVersion(major, minor);
    if (error != NO_ERROR) {
        Serial.print("Error trying to execute readFirmwareVersion(): ");
        errorToString(error, errorMessage, sizeof errorMessage);
        Serial.println(errorMessage);
        return;
    }
    Serial.print("major: ");
    Serial.print(major);
    Serial.print("\t");
    Serial.print("minor: ");
    Serial.print(minor);
    Serial.println();
    error = sensor.startPeriodicMeasurement(0);
    if (error != NO_ERROR) {
        Serial.print("Error trying to execute startPeriodicMeasurement(): ");
        errorToString(error, errorMessage, sizeof errorMessage);
        Serial.println(errorMessage);
        return;
    }

    set_microros_transports(); //(this line also mangles the serial output)
    delay(2000);

    allocator = rcl_get_default_allocator();
  
    rclc_support_init(&support, 0, NULL, &allocator);

    const char * node_name = "microros_node";
    
    rclc_node_init_default(&node, node_name, "", &support);

    rclc_publisher_init_default(&power, &node, 
        ROSIDL_GET_MSG_TYPE_SUPPORT(std_msgs, msg, Float32),
        topic1);
    
    rclc_publisher_init_default(&hrm, &node, 
        ROSIDL_GET_MSG_TYPE_SUPPORT(std_msgs, msg, Float32),
        topic2);

    rclc_publisher_init_default(&co2, &node, 
        ROSIDL_GET_MSG_TYPE_SUPPORT(std_msgs, msg, Float32),
        topic3);

    rclc_publisher_init_default(&temp, &node, 
        ROSIDL_GET_MSG_TYPE_SUPPORT(std_msgs, msg, Float32),
        topic4);

    rclc_publisher_init_default(&rh, &node, 
        ROSIDL_GET_MSG_TYPE_SUPPORT(std_msgs, msg, Float32),
        topic5);
        
    rclc_publisher_init_default(&exercise_time, &node, 
        ROSIDL_GET_MSG_TYPE_SUPPORT(std_msgs, msg, Float32),
        topic6);

    msg_pwer.data = 0;
    msg_hrm.data = 0;
    msg_co2.data = 0;
    msg_temp.data = 0;
    msg_rh.data = 0;
    msg_time.data = 0;

}

// ------------------- LOOP ----------------

void loop() {


    if (hr_found && !hr_connected) {
        if (!connectHR()) {
            Serial.println("Failed HR connect, retrying...");
        }
    }

    if (power_found && !power_connected) {
        if (!connectPower()) {
            Serial.println("Failed power connect, retrying...");
        }
    }

    delay(500);

    float co2Concentration = 0.0;
    float temperature = 0.0;
    float humidity = 0.0;
    delay(1500);
    error = sensor.blockingReadMeasurementData(co2Concentration, temperature,
                                               humidity);
    if (error != NO_ERROR) {
        Serial.print("Error trying to execute blockingReadMeasurementData(): ");
        errorToString(error, errorMessage, sizeof errorMessage);
        Serial.println(errorMessage);
        return;
    }
    //Serial.print("co2Concentration: ");
    Serial.print(co2Concentration);
    msg_co2.data = co2Concentration;
    Serial.print("\t");
    Serial.print("temperature: ");
    Serial.print(temperature);
    msg_temp.data = temperature;
    Serial.print("\t");
    Serial.print("humidity: ");
    Serial.print(humidity);
    msg_rh.data = humidity;
    Serial.println();

    msg_pwer.data = (float)current_power;
    msg_hrm.data = (float)bpm;

    current_time = millis();
    Serial.print("Time: ");
    Serial.println(current_time);
    msg_time.data = current_time;

    rcl_publish(&power, &msg_pwer, NULL);
    rcl_publish(&hrm, &msg_hrm, NULL);
    rcl_publish(&co2, &msg_co2, NULL);
    rcl_publish(&temp, &msg_temp, NULL);
    rcl_publish(&rh, &msg_rh, NULL);
    rcl_publish(&exercise_time, &msg_time, NULL);

}

