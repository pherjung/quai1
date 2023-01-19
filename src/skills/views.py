from django.shortcuts import render


def compare(request, switch=False):
    """
    Compare skills between two people
    request = Request_leave or Request_shift object
    switch: Boolean switch comparison
    """
    differences = {}
    for req in request:
        if compare:
            user2 = req.user_shift.owner
            user1 = req.giver_shift.owner
        else:
            user1 = req.user_shift.owner
            user2 = req.giver_shift.owner
        differences[req.request.id] = []
        if tuple(user1.route.all()) != tuple(user2.route.all()):
            diff_r2 = user2.route.all().difference(user1.route.all())
            route = tuple(diff_r2.values_list('full_name'))
            differences[req.request.id].append(route)

        if tuple(user1.vehicle.all()) != tuple(user2.vehicle.all()):
            diff_v2 = user2.vehicle.all().difference(user1.vehicle.all())
            vehicle = tuple(diff_v2.values_list('name'))
            differences[req.request.id].append(vehicle)

    return differences
