# Cross-node return route after a lab restart

During the layout migration, the routing client reached the local endpoint by Service IP, while remote Pod IP requests timed out and Service DNS lookups failed. Both nodes and CoreDNS reported Ready. Comparing the live node pod CIDRs and internal IPs with the node routing tables revealed a missing worker return route to the control-plane pod subnet.

The kindnet DaemonSet was restarted in the dedicated routing cluster and the missing route was restored inside its worker container using the current control-plane internal IP. Check the current node addresses and CIDRs before repeating this diagnosis. Restart survival of the route has not been tested.

This record supports reproduction of the earlier routing fixture. The [current research task](../../memory/status.md) uses workload resource and traffic histories.
