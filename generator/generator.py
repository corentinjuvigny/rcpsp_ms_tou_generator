import os
import random

import docplex.cp.model as cp

from job import Job, Position, RCPSP_Energy_Instance, RCPSP_Energy_Job, RCPSP_Instance


def load_psplib_instance(filename):
    """
    Loads PSPLIB instance from the file given by filename
    :param filename: name of the file containing the instance to be loaded
    :return: RCPSP_instance class instance containing the loaded instance
    """
    with open(filename) as f:
        line = f.readline().split()

        number_of_jobs = int(line[0])
        number_of_resources = int(line[1])

        line = f.readline().split()
        resource_capacities = []

        for capacity in line:
            resource_capacities.append(int(capacity))

        jobs = []

        for i in range(0, number_of_jobs):
            line = f.readline().split()
            duration = int(line[0])

            resource_req = []
            for j in range(0, number_of_resources):
                resource_req.append(int(line[1 + j]))

            number_of_successors = int(line[1 + number_of_resources])

            successors = []

            for j in range(0, number_of_successors):
                successors.append(int(line[1 + number_of_resources + 1 + j]) - 1)

            jobs.append(Job(duration, resource_req, number_of_successors, successors))

        return RCPSP_Instance(
            number_of_jobs, number_of_resources, resource_capacities, jobs
        )


def solve_instance(instance, timeout=60, verbose=False) -> tuple[RCPSP_Instance, float]:
    """
    Solves the given RCPSP instance using CP model, with a base timeout of 60 seconds
    :param instance: RCPSP_instance class - the instance to be solved
    :return: instance - RCPSP_instance class instance with the solution filled, gap - achieved solver gap
    """
    precedences = []
    resource_requirements = [[] for _ in range(instance.number_of_resources)]

    for i in range(instance.number_of_jobs):
        for p in instance.jobs[i].successors:
            precedences.append((i, p))

        for j in range(instance.number_of_resources):
            resource_requirements[j].append((i, instance.jobs[i].resource_requests[j]))

    model = cp.CpoModel()

    # create variables
    x = [
        cp.interval_var(size=instance.jobs[i].duration, name=str(i))
        for i in range(0, instance.number_of_jobs)
    ]

    # add objective
    model.add(
        cp.minimize(cp.max(cp.end_of(x[i]) for i in range(0, instance.number_of_jobs)))
    )

    # resource capacity constraints
    model.add(
        cp.sum(cp.pulse(x[i], q) for (i, q) in resource_requirements[k] if q > 0)
        <= instance.resource_capacities[k]
        for k in range(0, instance.number_of_resources)
    )

    # precedence constraints
    model.add(cp.end_before_start(x[i], x[j]) for (i, j) in precedences)

    sol = model.solve(TimeLimit=timeout, LogVerbosity="Terse" if verbose else "Quiet")

    if sol is None:
        raise ValueError("No solution found")

    obj = sol.get_objective_value()
    if obj is None or isinstance(obj, tuple):
        raise ValueError("No obj value found")

    instance.solution_length = int(obj)

    gap = sol.get_objective_gap()
    if gap is None:
        raise ValueError("No objective gap found")

    for i in range(len(x)):
        var_sol = sol.get_var_solution(x[i])
        if var_sol is not None:
            instance.jobs[i].start_time = int(var_sol.start)
            instance.jobs[i].end_time = int(var_sol.end)

    return instance, gap


def mark_ee_tasks(instance, position, percentage_of_ee):
    """
    Selects given percentage of tasks from selected part of the schedule to be marked as energy-consumption
    intensive
    :param instance: solved RCPSP_instance class instance
    :param position: part of the schedule from which the energy-consumption intensive tasks will be picked
    :param percentage_of_ee: percentage of tasks that will be picked from the given part of the schedule
    :return:
    """
    schedule_len = instance.solution_length

    min_start = 0
    max_end = schedule_len

    # if position == Position.BEGINNING:
    #     min_start = 0
    #     max_end = schedule_len / 3
    # elif position == Position.MIDDLE:
    #     min_start = schedule_len / 3
    #     max_end = 2 * schedule_len / 3
    # elif position == Position.END:
    #     min_start = 2 * schedule_len / 3
    #     max_end = schedule_len

    match position:
        case Position.BEGINNING:
            min_start = 0
            max_end = schedule_len / 3
        case Position.MIDDLE:
            min_start = schedule_len / 3
            max_end = 2 * schedule_len / 3
        case Position.END:
            min_start = 2 * schedule_len / 3
            max_end = schedule_len
        case Position.COMPLETE:
            min_start = 0
            max_end = schedule_len
        case _:
            raise ValueError(f"Unhandled position: {position}")

    tasks_in_position_idx = []

    for i in range(instance.number_of_jobs):
        if (
            instance.jobs[i].start_time >= min_start
            and instance.jobs[i].end_time <= max_end
        ):
            tasks_in_position_idx.append(i)

    random.shuffle(tasks_in_position_idx)

    number_of_selected_tasks = len(tasks_in_position_idx) * percentage_of_ee

    for i in range(0, int(number_of_selected_tasks)):
        instance.jobs[tasks_in_position_idx[i]].marked_ee = True

    return instance


def normalize_task_lengths(instance):
    """
    Normalizes processing times of tasks in the instance, so that the longest tasks are of length 8, tasks that
    result with duration of 0 are set to duration 1
    :param instance: RCPSP_instance class instance
    :return: RCPSP_instance class instance with normalized lengths of tasks
    """
    max_duration = 0

    for job in instance.jobs:
        if not job.marked_ee and job.duration > max_duration:
            max_duration = job.duration

    for job in instance.jobs:
        if not job.marked_ee:
            new_duration = job.duration / max_duration * 8
            if new_duration < 1:
                new_duration = 1
            job.duration = int(new_duration)

    return instance


def list_only_files(directory):
    """
    Lists all files from the given directory
    :param directory: directory to be listed
    :return: list of files from the directory
    """
    return [
        f for f in os.listdir(directory) if os.path.isfile(os.path.join(directory, f))
    ]


def load_instance(filename):
    """
    Loads energy-aware RCPSP instance from given file
    :param filename: file containing the instance
    :return: Loaded RCPSP_Energy_Instace class instance
    """
    f = open(filename)
    line = f.readline().split()

    number_of_jobs = int(line[0])
    number_of_resources = int(line[1])

    line = f.readline().split()
    resource_capacities = []

    for capacity in line:
        resource_capacities.append(int(capacity))

    jobs = []

    for i in range(0, number_of_jobs):
        line = f.readline().split()
        duration = int(line[0])

        resource_req = []
        for j in range(0, number_of_resources):
            resource_req.append(int(line[1 + j]))

        number_of_successors = int(line[1 + number_of_resources])

        successors = []

        for j in range(0, number_of_successors):
            successors.append(int(line[1 + number_of_resources + 1 + j]))

        jobs.append(
            RCPSP_Energy_Job(duration, resource_req, number_of_successors, successors)
        )

    line = f.readline().split()

    costs = []
    for c in line:
        costs.append(int(float(c)))

    f.close()

    return RCPSP_Energy_Instance(
        number_of_jobs, number_of_resources, resource_capacities, jobs, costs
    )


def compute_rcpsp_solution(instance):
    """
    Computes optimal value of the given RCPSP instance using CP model
    :param instance: RCPSP_Instance class intance
    :return: objective value, model solution, CP mode variables
    """
    precedences = []
    resource_requirements = [[] for _ in range(instance.number_of_resources)]

    for i in range(instance.number_of_jobs):
        for p in instance.jobs[i].successors:
            precedences.append((i, p))

        for j in range(instance.number_of_resources):
            resource_requirements[j].append((i, instance.jobs[i].resource_requests[j]))

    model = cp.CpoModel()

    # create variables
    x = [
        cp.interval_var(size=instance.jobs[i].duration, name=str(i))
        for i in range(0, instance.number_of_jobs)
    ]

    # set objective
    model.add(
        cp.minimize(cp.max(cp.end_of(x[i]) for i in range(0, instance.number_of_jobs)))
    )

    # resource capacity constraints
    model.add(
        cp.sum(cp.pulse(x[i], q) for (i, q) in resource_requirements[k])
        <= instance.resource_capacities[k]
        for k in range(0, instance.number_of_resources)
    )

    # precedence constraints
    model.add(cp.end_before_start(x[i], x[j]) for (i, j) in precedences)

    sol = model.solve()
    if sol is None:
        raise RuntimeError("No solution found")

    obj = sol.get_objective_value()
    if not obj or isinstance(obj, tuple):
        raise RuntimeError("No objective value")

    return obj, sol, x


def compute_rcpsp_solution_with_shifts(instance, shifts):
    """
    Computes the optimal value of the RCPSP instance, considering the work shifts of the resources
    :param instance: RCPSP_Instance instance
    :param shifts: list of shift lengths of given resources
    :return: objective value, model solution, CP mode variables
    """
    precedences = []
    resource_requirements = [[] for _ in range(instance.number_of_resources)]

    for i in range(instance.number_of_jobs):
        for p in instance.jobs[i].successors:
            precedences.append((i, p))

        for j in range(instance.number_of_resources):
            resource_requirements[j].append((i, instance.jobs[i].resource_requests[j]))

    model = cp.CpoModel()

    # create variables
    x = [
        cp.interval_var(size=instance.jobs[i].duration, name=str(i))
        for i in range(0, instance.number_of_jobs)
    ]

    # set the objective
    model.add(
        cp.minimize(cp.max(cp.end_of(x[i]) for i in range(0, instance.number_of_jobs)))
    )

    # resource capacity constraints
    model.add(
        cp.sum(cp.pulse(x[i], q) for (i, q) in resource_requirements[k])
        <= instance.resource_capacities[k]
        for k in range(0, instance.number_of_resources)
    )

    # precedence constraints
    model.add(cp.end_before_start(x[i], x[j]) for (i, j) in precedences)

    period = 24

    # iterates over all resources, for each task that requires the resource forbids extent outside the resources' shifts
    for r in range(len(instance.resource_capacities)):
        for i in range(len(instance.jobs)):
            if instance.jobs[i].resource_requests[r] > 0 and r > 0:
                forbidden_intervals = cp.CpoStepFunction()

                for n in range(1000):
                    start = n * period
                    end = start + shifts[r]
                    forbidden_intervals.add_value(start, end, 1)

                model.add(cp.forbid_extent(x[i], forbidden_intervals))

    sol = model.solve()
    if sol is None:
        raise RuntimeError("No solution found")

    obj = sol.get_objective_value()
    if not obj or isinstance(obj, tuple):
        raise RuntimeError("No objective value found")

    return obj, sol, x


def compute_shifts(instance):
    """
    Computes shortest possible shifts for each resource so that the whole schedule fits into 96 intervals
    :param instance: RCPSP_Instance for which the shifts should be computed
    :return: list of shifts of length m for each resource
    """
    initial_obj, sol, x = compute_rcpsp_solution(instance)

    # check if initial schedule fits into 96 intervals, stop the process as unsuccessful otherwise
    if initial_obj > 96:
        print(
            "Error: Initial schedule cannot fit into 96 intervals, cannot compute shifts - try with different PSPLIB instance"
        )
        exit(1)

    instance.costs = [0 for i in range(168)]

    schedule = []

    for i in range(len(x)):
        var_sol = sol.get_var_solution(x[i])
        if var_sol is None:
            raise ValueError("No solution found for job {}".format(i))
        schedule.append((var_sol.start, var_sol.end))

        instance.jobs[i].start_time = var_sol.start
        instance.jobs[i].end_time = var_sol.end

    latest_shifts = [8 for i in range(instance.number_of_resources)]

    latest_shifts[0] = 24

    obj, sol, x = compute_rcpsp_solution_with_shifts(instance, latest_shifts)

    counter = 0

    while obj > 96 and obj >= initial_obj:
        for i in range(len(x)):
            var_sol = sol.get_var_solution(x[i])
            if var_sol is None:
                raise ValueError("No solution found for job {}".format(i))
            schedule.append((var_sol.start, var_sol.end))

            instance.jobs[i].start_time = var_sol.start
            instance.jobs[i].end_time = var_sol.end

        # pick the tasks that end the latest that do not have 24h shift and prolong their resources shifts by 2

        resources_latest = []
        latest_time = 0

        for job in instance.jobs:
            for i in range(1, instance.number_of_resources):
                if job.resource_requests[i] > 0 and latest_shifts[i] < 24:
                    if job.end_time >= latest_time:
                        if job.end_time > latest_time:
                            latest_time = job.end_time
                            resources_latest = []
                            resources_latest.append(i)

                        else:
                            resources_latest.append(i)

        resources_latest = list(dict.fromkeys(resources_latest))
        for resource in resources_latest:
            latest_shifts[resource] += 2

        counter += 1

        obj, sol, x = compute_rcpsp_solution_with_shifts(instance, latest_shifts)

    for i in range(len(x)):
        var_sol = sol.get_var_solution(x[i])
        if var_sol is None:
            raise ValueError("No solution found for job {}".format(i))
        schedule.append((var_sol.start, var_sol.end))

        instance.jobs[i].start_time = var_sol.start
        instance.jobs[i].end_time = var_sol.end

    return latest_shifts


def create_merged_instance(marked_instances):
    """
    Merges the instances with marked en. consumption intensive tasks into one instance
    :param marked_instances: list of RCPSP_Instance instances with marked energy consumption intensive tasks
    :return: merged RCPSP_Instance instance
    """
    max_number_of_resources = 0
    max_solution_length = 0
    total_number_of_jobs = 0

    for instance in marked_instances:
        if instance.number_of_resources > max_number_of_resources:
            max_number_of_resources = instance.number_of_resources

        if instance.solution_length > max_solution_length:
            max_solution_length = instance.solution_length

        total_number_of_jobs += instance.number_of_jobs

    max_resources_capacities = [0 for i in range(max_number_of_resources)]

    for i in range(max_number_of_resources):
        max_capacity = 0

        for instance in marked_instances:
            if i < instance.number_of_resources:
                if instance.resource_capacities[i] > max_capacity:
                    max_capacity = instance.resource_capacities[i]

        max_resources_capacities[i] = max_capacity

    resource_capacities = [1] + max_resources_capacities

    # duration, resource_requests, number_of_successors, successors
    jobs = []
    current_num_of_jobs = 0
    for inst in marked_instances:
        for job in inst.jobs:
            duration = job.duration if job.duration != 0 else 1
            if job.marked_ee:
                resource_requests = [1]
                for i in range(max_number_of_resources):
                    resource_requests.append(0)
            else:
                resource_requests = [0]
                for i in range(max_number_of_resources):
                    if i < len(job.resource_requests):
                        resource_requests.append(job.resource_requests[i])
                    else:
                        resource_requests.append(0)

            number_of_successors = job.number_of_successors
            successors = [
                job.successors[i] + current_num_of_jobs
                for i in range(job.number_of_successors)
            ]

            jobs.append(
                Job(duration, resource_requests, number_of_successors, successors)
            )

        current_num_of_jobs += len(inst.jobs)

    return RCPSP_Instance(
        len(jobs), max_number_of_resources + 1, resource_capacities, jobs
    )


def get_random_cost_vector(length):
    """
    picks random profile from the available energy profiles available in energy_profiles/dt/ folder,
     periodically repeats it up to the given length
    :param length: desired length of the energy cost vector
    :return: energy cost vector of given length
    """
    year_part = random.choice(["autumn", "spring", "summer", "winter"])
    week_number = random.choice([str(i) for i in range(1, 11)])

    filename = "dt_" + year_part + "_" + week_number + ".txt"

    final_profile = []
    profile = []

    with open("energy_profiles/dt/" + filename, "r") as f:
        lines = f.readlines()

        for line in lines:
            numbers = line.split()

            for num in numbers:
                profile.append(num)

    for i in range(length):
        final_profile.append(profile[i % len(profile)])

    return final_profile


def get_cost_vectors(season, number):
    """
    Loads desired dt and vdt profile form the /energy_profiles/dt and /energy_profiles/vdt folder
    :param season: season of the profile
    :param number: number of the profile
    :return: vector of costs c and c'
    """
    filename_dt = "dt_" + season + "_" + str(number) + ".txt"

    profile_dt = []

    with open("energy_profiles/dt/" + filename_dt, "r") as f:
        lines = f.readlines()

        for line in lines:
            numbers = line.split()

            for num in numbers:
                profile_dt.append(num)

    filename_vdt = "vdt_" + season + "_" + str(number) + ".txt"

    profile_vdt = []

    with open("energy_profiles/vdt/" + filename_vdt, "r") as f:
        lines = f.readlines()

        for line in lines:
            numbers = line.split()

            for num in numbers:
                profile_vdt.append(num)

    return profile_dt, profile_vdt


def write_instance_shifts(instance, profile, shifts, name):
    """
    Writes the given instance with given cost profile and shifts into the file of given name in the instances folder
    :param instance: RCPSP_Instance to be written
    :param profile: energy cost profile c
    :param shifts: vector of shifts of the resource
    :param name: name of the file
    :return:
    """
    f = open("instances/" + name, "w+")

    f.write(
        str(instance.number_of_jobs) + " " + str(instance.number_of_resources) + "\n"
    )

    for res in instance.resource_capacities:
        f.write(str(res) + " ")
    f.write("\n")

    for shift in shifts:
        f.write(str(shift) + " ")
    f.write("\n")

    for job in instance.jobs:
        f.write(str(job.duration) + " ")

        for req in job.resource_requests:
            f.write(str(req) + " ")

        f.write(str(job.number_of_successors) + " ")

        for suc in job.successors:
            f.write(str(suc) + " ")

        f.write("\n")

    for price in profile:
        f.write(price + " ")

    f.write("\n")
    f.close()


def write_instance(instance, profile, name, folder="instances"):
    """
    Writes instance without shifts into a file in the instances/ folder
    :param instance: RCPSP_Instance to be written
    :param profile: energy costs profile c
    :param name: name of the written instance file
    :return:
    """
    if not os.path.exists(folder):
        os.makedirs(folder)
    with open(f"{folder}/" + name, "w") as f:
        f.write(f"{instance.number_of_jobs} {instance.number_of_resources}\n")

        for res in instance.resource_capacities:
            f.write(str(res) + " ")
        f.write("\n")

        for job in instance.jobs:
            f.write(str(job.duration) + " ")

            for req in job.resource_requests:
                f.write(str(req) + " ")

            f.write(str(job.number_of_successors) + " ")

            for succ in job.successors:
                f.write(str(succ) + " ")

            f.write("\n")

        for price in profile:
            f.write(price + " ")

        f.write("\n")


def generate_scalability_instances(
    repository: str = "instances",
    proportion: float = 0.2,
    n: int = 20,
    m: int = 20,
    lm: int = 1,
):
    """
    Generator for the scalability instances - example of generating instances without shifts
    Creates m sets of n instances, with based on merging increasing number of PSPLIB instances
    In this case energy-cost intensive tasks are selected from the middle part of the schedule
    and h set to double of the RCPSP solution makespan, with trivial modifications to this function,
    other kinds of datasets for scheduling without shifts can be created
    :return:
    """

    gap_threshold = 0.03

    for number_of_instances in range(lm, m + 1):
        for instance_number in range(6, 5 + n + 1):
            print(f"Generating instance {number_of_instances}_{instance_number}")
            gap = 1.0
            while gap > gap_threshold:
                try:
                    instances = []
                    psplib_instances = os.listdir("psplib_instances/j30")

                    for i in range(number_of_instances):
                        instances.append(random.choice(psplib_instances))

                    marked_instances = []

                    for instance_file in instances:
                        loaded_instance = load_psplib_instance(
                            "psplib_instances/j30/" + instance_file
                        )
                        solved_instance, _ = solve_instance(loaded_instance)
                        # marked_instance = mark_ee_tasks(solved_instance, Position.MIDDLE, 0.25)
                        marked_instance = mark_ee_tasks(
                            solved_instance, Position.COMPLETE, proportion
                        )
                        marked_instances.append(marked_instance)

                    merged_instance = create_merged_instance(marked_instances)
                    solved_merged_instance, gap = solve_instance(merged_instance, 120)

                    if not solved_merged_instance.solution_length:
                        print("Failed to solve merged instance")
                        continue

                    if gap <= gap_threshold:
                        profile = get_random_cost_vector(
                            solved_merged_instance.solution_length * 2
                        )
                        write_instance(
                            solved_merged_instance,
                            profile,
                            f"{number_of_instances}_{instance_number}.txt",
                            repository,
                        )
                    else:
                        print(f"File is invalid because gap to high: {100 * gap}%")
                except Exception as e:
                    print(
                        f"Error occurred while generating instance {instance_number}: {e}"
                    )


def generate_seasons_dataset():
    """
    Script used for generating the seasons datasets - example of generating instances
    for rescheduling based on the current season, energy-cost intensive tasks are picked from the middle of the schedule
    with trivial modifications to this function, other kinds of rescheduling datasets can be created
    :return:
    """
    seasons = ["autumn", "summer", "spring", "winter"]

    for instance_number in range(1, 31):
        gap = 1
        while gap != 0:
            instances = []
            psplib_instances = os.listdir("psplib_instances/j30")

            for i in range(2):
                instances.append(random.choice(psplib_instances))

            marked_instances = []

            for instance_file in instances:
                loaded_instance = load_psplib_instance(
                    "psplib_instances/j30/" + instance_file
                )
                solved_instance, _ = solve_instance(loaded_instance)
                marked_instance = mark_ee_tasks(solved_instance, Position.MIDDLE, 0.75)
                normalized_instance = normalize_task_lengths(marked_instance)
                solved_normalized_instance, _ = solve_instance(normalized_instance)
                marked_instances.append(solved_normalized_instance)

            merged_instance = create_merged_instance(marked_instances)
            solved_merged_instance, gap = solve_instance(merged_instance)

            if gap == 0:
                latest_shifts = compute_shifts(merged_instance)

                if len(latest_shifts) == 0:
                    gap = 1
                    continue

                for season in seasons:
                    profile_dt, profile_vdt = get_cost_vectors(season, instance_number)
                    write_instance_shifts(
                        solved_merged_instance,
                        profile_dt,
                        latest_shifts,
                        "dt_" + season + "_" + str(instance_number) + ".txt",
                    )

                    write_instance_shifts(
                        solved_merged_instance,
                        profile_vdt,
                        latest_shifts,
                        "vdt_" + season + "_" + str(instance_number) + ".txt",
                    )


def get_dummy_profile():
    """
    Creates simplified prediction profile in length of 168 intervals
    :return: vector c of simplified predition energy costs
    """
    profile = []

    for i in range(14):
        for j in range(4):
            profile.append("50")
        for j in range(8):
            profile.append("250")

    return profile


def generate_randomized_datasets():
    """
    Script used for generating of random rescheduling instances with day ahead, interday and simplified vector c
    - example of generating instances
    based on random PSPLIB instance and energy prices profile,
     energy-cost intensive tasks are picked from the middle of the schedule
    with trivial modifications to this function, other kinds of rescheduling datasets can be created
    :return:
    """
    NUMBER_OF_MERGED_INSTANCES = 2

    for instance_number in range(1, 21):
        gap = 1
        while gap != 0:
            instances = []
            psplib_instances = os.listdir("psplib_instances/j30")

            for i in range(NUMBER_OF_MERGED_INSTANCES):
                instances.append(random.choice(psplib_instances))

            marked_instances = []

            for instance_file in instances:
                loaded_instance = load_psplib_instance(
                    "psplib_instances/j30/" + instance_file
                )
                solved_instance, _ = solve_instance(loaded_instance)
                marked_instance = mark_ee_tasks(solved_instance, Position.MIDDLE, 0.75)
                normalized_instance = normalize_task_lengths(marked_instance)
                solved_normalized_instance, _ = solve_instance(normalized_instance)
                marked_instances.append(solved_normalized_instance)

            merged_instance = create_merged_instance(marked_instances)
            solved_merged_instance, gap = solve_instance(merged_instance)

            if gap == 0:
                latest_shifts = compute_shifts(merged_instance)

                if len(latest_shifts) == 0:
                    gap = 1
                    continue

                season = random.choice(["autumn", "summer", "spring", "winter"])
                number = random.choice([str(i) for i in range(1, 11)])

                profile_dt, profile_vdt = get_cost_vectors(season, number)
                dummy_profile = get_dummy_profile()
                write_instance_shifts(
                    solved_merged_instance,
                    profile_dt,
                    latest_shifts,
                    "dt_" + str(instance_number) + ".txt",
                )

                write_instance_shifts(
                    solved_merged_instance,
                    profile_vdt,
                    latest_shifts,
                    "vdt_" + str(instance_number) + ".txt",
                )

                write_instance_shifts(
                    solved_merged_instance,
                    dummy_profile,
                    latest_shifts,
                    "simple_" + str(instance_number) + ".txt",
                )


if __name__ == "__main__":
    generate_scalability_instances(
        repository="instances-highly-sparsely-large", m=20, n=1, proportion=0.05, lm=6
    )
    # generate_seasons_dataset()
    # generate_randomized_datasets()
