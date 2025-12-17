import rclpy
from rclpy.node import Node

from std_msgs.msg import Float32

class DataReaderNode(Node):
    def __init__ (self):
        super().__init__('data_reader_node')
        self.subscription_power = self.create_subscription(Float32,'Power',self.enter_power,10)
        self.subscription_heartrate = self.create_subscription(Float32,'HeartRate',self.enter_heartrate,10)
        self.subscription_cadence = self.create_subscription(Float32,'Cadence',self.enter_cadence,10)
        self.subscription_CO2 = self.create_subscription(Float32,'CO2',self.enter_CO2,10)
        self.subscription_temperature = self.create_subscription(Float32,'Temperature',self.enter_temperature,10)
        self.subscription_rel_humid = self.create_subscription(Float32,'Rel_Humid',self.enter_rel_humid,10)
        self.subscription_time = self.create_subscription(Float32,'Exercise_Timer',self.record_data,10)

        self.recording_filename = input('Enter recording file name: ')
        self.recording_filename_full = '/home/nate/exercise_data/'+self.recording_filename+'.txt'

        with open(self.recording_filename_full,"x") as self.recording_file:
            self.recording_file.close()

        self.get_logger().info("File created, Data Recording begun")

        self.first_read_time = True

    def enter_power(self, msg):
        self.power_data = msg.data
    
    def enter_heartrate(self, msg):
        self.heartrate_data = msg.data

    def enter_cadence(self, msg):
        self.cadence_data = msg.data

    def enter_CO2(self, msg):
        self.CO2_data = msg.data

    def enter_temperature(self, msg):
        self.temperature_data = msg.data

    def enter_rel_humid(self, msg):
        self.rel_humid_data = msg.data
    
    def record_data(self, msg):
        self.topic_timer_data = msg.data
        if self.first_read_time == True:
            self.first_timer_data = self.topic_timer_data
            self.topic_timer_data = 0
            self.first_read_time = False
        else:
            self.topic_timer_data = self.topic_timer_data - self.first_timer_data
        self.outgoing_message = (str(self.topic_timer_data) 
            + ' power:'+str(self.power_data) 
            + ' heartrate:'+str(self.heartrate_data) 
            + ' cadence:'+str(self.cadence_data)
            + ' CO2:'+str(self.CO2_data)
            + ' temperature:'+str(self.temperature_data)
            + ' rel_humid:'+str(self.rel_humid_data)
            +'\n')
        self.recording_file = open(self.recording_filename_full,"a")
        self.recording_file.write(self.outgoing_message)
        self.recording_file.close()
        self.get_logger().info("Data Recorded")
    

    

def main(args=None):
    rclpy.init(args=args)
    data_reader_node = DataReaderNode()
    rclpy.spin(data_reader_node)

    data_reader_node.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()
    