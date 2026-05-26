from enum import Enum

class Job:
    def __init__(self, duration, resource_requests, number_of_successors, successors):
        self.duration = duration
        self.resource_requests = resource_requests
        self.number_of_successors = number_of_successors
        self.successors = successors
        self.start_time = None
        self.end_time = None
        self.marked_ee = False

    def __str__(self):
        return "Duration: " + str(self.duration) + "\nResource requests: " + str(self.resource_requests) + \
               "\nSuccessors: " + str(self.successors) + "\nStart time: " + str(self.start_time) + "\n End time: " + str(self.end_time)


class RCPSP_Instance:
    def __init__(self, number_of_jobs, number_of_resources, resource_capacities, jobs):
        self.number_of_jobs = number_of_jobs
        self.number_of_resources = number_of_resources
        self.resource_capacities = resource_capacities
        self.jobs = jobs
        self.solution_length = None
        self.costs = None

    def __str__(self):
        return "N. Jobs: " + str(self.number_of_jobs) + "\nN. resources " + str(self.number_of_resources) + \
               "\nResource capacities: " + str(self.resource_capacities) + \
               "\nJobs: \n" + str([str(j) for j in self.jobs]) + "\nSolution len: " + str(self.solution_length)


class Position(Enum):
    BEGINNING = 1
    MIDDLE = 2
    END = 3
    COMPLETE = 4

class RCPSP_Energy_Job:
    def __init__(self, duration, resource_requests, number_of_successors, successors):
        self.duration = duration
        self.resource_requests = resource_requests
        self.number_of_successors = number_of_successors
        self.successors = successors
        self.marked_ee = False
        self.start_time = None
        self.end_time = None

    def __str__(self):
        return "Duration: " + str(self.duration) + "\nResource requests: " + str(self.resource_requests) + \
               "\nSuccessors: " + str(self.successors) + "\nStart time: " + str(self.start_time) + "\n End time: " + str(self.end_time)


class RCPSP_Energy_Instance:
    def __init__(self, number_of_jobs, number_of_resources, resource_capacities, jobs, costs):
        self.number_of_jobs = number_of_jobs
        self.number_of_resources = number_of_resources
        self.resource_capacities = resource_capacities
        self.jobs = jobs
        self.costs = costs
        self.solution_length = None

        # Transitions
        self.onOffTime = 1
        self.offOnTime = 2
        self.onIdleTime = 0
        self.idleOnTime = 0

        self.onOffCost = 1
        self.offOnCost = 5
        self.onIdleCost = 0
        self.idleOnCost = 0

        self.on_cost = 4
        self.off_cost = 0
        self.idle_cost = 2

        self.firstOn = 1 + self.offOnTime
        self.lastOn = len(self.costs) - 1 - self.onOffTime

    def __str__(self):
        return "N. Jobs: " + str(self.number_of_jobs) + "\nN. resources " + str(self.number_of_resources) + \
               "\nResource capacities: " + str(self.resource_capacities) + \
               "\nJobs: \n" + str([str(j) for j in self.jobs]) + "\nSolution len: " + str(self.solution_length)
