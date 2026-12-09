# Ansible Playbooks

```text
playbooks/
├── bootstrap.yml
├── disable_icmp.yml
├── maintenance.yml
└── setup_tg_alerts.yml
```

## General Vars
`target_group=all`

---
## bootstrap.yml
### Tags:
`stage1` `stage2`
### Vars:
`ssh_auth_mode` - set an authentication method: *key (default)*, *password* or *both*
### Run:
```shell
ansible-playbook playbooks/bootstrap.yml -e "target_group=all ssh_auth_mode=key"
```
---
## maintenance.yml
### Tags:
`packages` `update` `reboot`

By default, if you do not set tags, the playbook will only install packages and extra packages on servers.
### Vars
`time=02:00` - set reboot time

### Run:
```shell
ansible-playbook playbooks/maintenance.yml -e "time=02:00 target_group=all" --tags packages,update,reboot
```
---
## disable_icmp.yml
```shell
ansible-playbook playbooks/disable_icmp.yml -e "target_group=all"
```








