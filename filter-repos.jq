.[] | select(.owner.login != "eltonaguiar") | {full_name: .full_name, owner: .owner.login, private: .private}
