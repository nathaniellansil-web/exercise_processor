import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
import matplotlib.pyplot as plt
import torch.optim as optim
import pandas as pd
from torch.utils.data import Dataset, DataLoader
import math
import time

def read_file(file_route):
    with open (file_route, "r") as file_read:
        raw_lines = file_read.readlines()
        file_read.close()
    number_raw_lines = len(raw_lines)

    read_data_list = []

    for line in raw_lines:

        split_line = line.split()

        timestamp_value = 0
        power_value = 0
        heartrate_value = 0
        cadence_value = 0
        CO2_value = 0
        temperature_value = 0
        rel_humid_value = 0

        for entry in split_line:
            if "power:" in entry:
                power_value = float(entry[6:])    
            elif "heartrate:" in entry:
                heartrate_value = float(entry[10:])    
            elif "cadence:" in entry:
                cadence_value = float(entry[8:])
            elif "CO2:" in entry:
                CO2_value = float(entry[4:])
            elif "temperature:" in entry:
                temperature_value = float(entry[12:])
            elif "rel_humid:" in entry:
                rel_humid_value = float(entry[10:])
            else:
                timestamp_value = float(entry)

        read_data_list_line = [timestamp_value,power_value,heartrate_value,cadence_value,CO2_value,temperature_value,rel_humid_value]
        read_data_list.append(read_data_list_line)

    read_data_array = np.array(read_data_list)
    return read_data_array

def nn_data_preparation(input_data_array,vo2_max,outputType = "AvgHR"):
    power_avg = float(np.mean(input_data_array[:,1]))
    heartrate_avg = float(np.mean(input_data_array[:,2]))
    heartrate_max = float(np.max(input_data_array[:,2]))
    #vo2_max = float(input('Enter your VO2 Max score: '))

    scaling_factor_vo2_max = 60
    scaling_factor_avg_hr = 180
    scaling_factor_max_hr = 210
    scaling_factor_power = 300
    
    scaled_vo2_max = vo2_max/scaling_factor_vo2_max
    scaled_avg_hr = heartrate_avg/scaling_factor_avg_hr
    scaled_max_hr = heartrate_max/scaling_factor_max_hr
    scaled_power = power_avg/scaling_factor_power

    if outputType == "AvgHR":
        nn_datalist = [scaled_vo2_max,scaled_max_hr,scaled_power]
    else:
        nn_datalist = [scaled_vo2_max,scaled_avg_hr,scaled_max_hr]

    nn_datatorch = torch.tensor(nn_datalist)
    
    return nn_datatorch

def retrieve_avg_hr_pow (input_data_array):
   heartrate_avg = float(np.mean(input_data_array[:,2]))
   power_avg = float(np.mean(input_data_array[:,1]))
   return heartrate_avg, power_avg

def isolate_atmospheric_data (input_data_array):
   time_column = input_data_array[:,0]
   co2_column = input_data_array[:,4]
   temperature_column = input_data_array[:,5]
   rel_humid_column = input_data_array[:,6]
   return time_column, co2_column, temperature_column, rel_humid_column

def isolate_performance_data (input_data_array):
   time_column = input_data_array[:,0]
   heartrate_column = input_data_array[:,2]
   power_column = input_data_array[:,1]
   return time_column, heartrate_column, power_column

def rolling_average (input_data_array, input_average_dist):
   input_data_column = input_data_array.tolist()
   output_avg_column = []
   for item in range(len(input_data_column)):
      if item == 0:
         output_avg_column.append(input_data_column[0])
      elif item - input_average_dist < 0:
         output_avg_column.append(sum(input_data_column[0:item])/len(input_data_column[0:item]))
      else:
         output_avg_column.append(sum(input_data_column[(item-input_average_dist):item])/input_average_dist)
   output_avg_array = np.array(output_avg_column)
   return output_avg_array

class HeartRateNet(nn.Module):
  def __init__(self):
    super(HeartRateNet, self).__init__()
    self.layer1 = nn.Linear(3, 50)
    self.layer2 = nn.Linear(50, 50)
    self.layer3 = nn.Linear(50, 10)
    self.layer4 = nn.Linear(10, 1)

  def forward(self, input):
    activation1 = F.relu(self.layer1(input))
    activation2 = F.relu(self.layer2(activation1))
    activation3 = F.relu(self.layer3(activation2))
    output = self.layer4(activation3)
    #print(input)
    #print(output)
    return output

class PowerNet(nn.Module):
  def __init__(self):
    super(PowerNet, self).__init__()
    self.layer1 = nn.Linear(3, 50)
    self.layer2 = nn.Linear(50, 50)
    self.layer3 = nn.Linear(50, 10)
    self.layer4 = nn.Linear(10, 1)

  def forward(self, input):
    activation1 = F.relu(self.layer1(input))
    activation2 = F.relu(self.layer2(activation1))
    activation3 = F.relu(self.layer3(activation2))
    output = self.layer4(activation3)
    return output

def main():
    filename = input('Enter your exercise file name: ')
    file = "/home/nate/exercise_data/" + filename
    data_array = read_file(file)
    vo2_max = float(input('Enter your VO2 Max score: '))
    avg_hr_nn_input_data = nn_data_preparation(data_array, vo2_max, "AvgHR")
    power_nn_input_data = nn_data_preparation(data_array, vo2_max, "Power")

    #print(data_array)

    heart_rate_model = HeartRateNet()
    heart_rate_model.load_state_dict(torch.load("/home/nate/exercise_nn_model_weights/V3HeartRateModelWeights.pth", weights_only=True))
    approx_outdoor_avg_hr_scaled = heart_rate_model(avg_hr_nn_input_data)

    power_model = PowerNet()
    power_model.load_state_dict(torch.load("/home/nate/exercise_nn_model_weights/V3PowerModelWeights.pth", weights_only=True))
    approx_outdoor_power_scaled = power_model(power_nn_input_data)

    approx_outdoor_avg_hr = (approx_outdoor_avg_hr_scaled.item()) * 180
    approx_outdoor_power = (approx_outdoor_power_scaled.item()) * 300

    indoor_avg_hr, indoor_power = retrieve_avg_hr_pow(data_array)

    print('|||||||||||||||||||||||||||||||||||||||||||||||')

    print('Approximate Outdoor Average Heart Rate: ' + str(approx_outdoor_avg_hr))
    print('Approximate Outdoor Average Power: ' + str(approx_outdoor_power))

    print('Indoor Average Heart Rate: ' + str(indoor_avg_hr))
    print('Indoor Average Power: ' + str(indoor_power))

    print('|||||||||||||||||||||||||||||||||||||||||||||||')

    heart_rate_difference = indoor_avg_hr - approx_outdoor_avg_hr

    if heart_rate_difference > 0:
        print('Compared to an equivalent outdoor exercise, your average heart rate was ' + str(heart_rate_difference) + ' BPM higher during this exercise.')
    if heart_rate_difference > 10:
       print('This is a significant difference, and may be due to increased temperature, humidity, or CO2 levels in your environment')
    if heart_rate_difference < 0:
       print('Compared to an equivalent outdoor exercise, your average heart rate was ' + str(-heart_rate_difference) + ' BPM lower during this exercise')
    if heart_rate_difference < -10:
        print('This is a significant difference. Your environment seems to be well optimized for exercise.')
    

    print('|||||||||||||||||||||||||||||||||||||||||||||||')

    atmos_time_data, atmos_co2_data, atmos_temp_data, atmos_humidity_data = isolate_atmospheric_data(data_array)

    performance_time_data, performance_hr_data, performance_power_data = isolate_performance_data(data_array)
    performance_power_data_rolling = rolling_average(performance_power_data,6)

    power_heart_rate_ratio = performance_power_data_rolling / performance_hr_data

    average_co2_level = np.mean(atmos_co2_data)


    plot1, axis1 = plt.subplots(3,1)
    plot1.suptitle('Exercise Environment Atmospheric Conditions', color = 'b')

    axis1[0].plot(atmos_time_data, atmos_co2_data)
    axis1[1].plot(atmos_time_data, atmos_temp_data)
    axis1[2].plot(atmos_time_data, atmos_humidity_data)

    axis1[0].axes.get_xaxis().set_visible(False)
    axis1[1].axes.get_xaxis().set_visible(False)
    axis1[2].set_xlabel('Time')

    axis1[0].set_ylabel('CO2 (PPM)')
    axis1[1].set_ylabel('Temp (*C)')
    axis1[2].set_ylabel('Rel Humidity')

    plot1.show()

    plot2, axis2 = plt.subplots(2,1)
    plot2.suptitle('Exercise Performance Data', color = 'r')

    axis2[0].plot(performance_time_data, performance_hr_data, color = 'r')
    axis2[1].plot(performance_time_data, performance_power_data_rolling, color = 'r')

    axis2[0].axes.get_xaxis().set_visible(False)
    axis2[1].set_xlabel('Time')

    axis2[0].set_ylabel('Heart Rate')
    axis2[1].set_ylabel('Power')

    plot2.show()

    plot3, axis3 = plt.subplots()
    plot3.suptitle('Exercise Environment CO2 vs Power / Heart Rate Ratio', color = 'm')

    axis3.plot(atmos_time_data, atmos_co2_data)
    axis3.set_ylabel('CO2 (PPM)', color = 'b')
    axis3.set_xlabel('Time')
    axis4 = axis3.twinx()
    axis4.plot(atmos_time_data, power_heart_rate_ratio, color = 'r')
    axis4.set_ylabel('Power / Heart Rate Ratio', color = 'r')

    plot3.show()

    plot1name = input('Save atmospheric data plot as ___.png: ')
    plot1route = '/home/nate/exercise_atmos_output_plots/'+plot1name+'.png'
    plot1.savefig(plot1route)

    plot2name = input('Save performance data plot as ___.png: ')
    plot2route = '/home/nate/exercise_atmos_output_plots/'+plot2name+'.png'
    plot2.savefig(plot2route)

    plot3name = input('Save performance data plot as ___.png: ')
    plot3route = '/home/nate/exercise_atmos_output_plots/'+plot3name+'.png'
    plot3.savefig(plot3route)

    plt.close()
    return()

if __name__ == '__main__':
    main()