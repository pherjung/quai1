def compare(giver, asker):
    """
    Return skills that asker has that giver doesn't have
    :option giver: User
    :type giver: CustomUser
    :option asker: User
    :type asker: CustomUser
    """
    differences = []
    # Search for differences in the Route
    diff_r2 = giver.route.all().difference(asker.route.all())
    route = tuple(diff_r2.values_list('full_name'))
    differences.append(route)
    # Search for differences in the vehicle
    diff_v2 = giver.vehicle.all().difference(asker.vehicle.all())
    vehicle = tuple(diff_v2.values_list('name'))
    differences.append(vehicle)

    return differences if any(differences) else None
