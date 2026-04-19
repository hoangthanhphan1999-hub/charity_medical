# Deployment Checklist - Charity Medical Screening System

Use this checklist to ensure proper deployment to AWS EC2.

## ☁️ **AWS Infrastructure Setup**

### RDS PostgreSQL Database

- [ ] **Create RDS Instance**
  - [ ] Engine: PostgreSQL 15.x
  - [ ] Instance class: db.t3.micro (minimum) or db.t3.small (recommended)
  - [ ] Storage: 20 GB SSD (General Purpose)
  - [ ] Public accessibility: No (security best practice)
  - [ ] VPC: Same as EC2 instance
  - [ ] Database name: `charity_medical`
  - [ ] Master username: Create secure username
  - [ ] Master password: Create strong password (save securely!)

- [ ] **Configure Security Group**
  - [ ] Allow inbound PostgreSQL (port 5432) from EC2 security group
  - [ ] Name: `charity-medical-rds-sg`

- [ ] **Note Connection Details**
  - [ ] Endpoint: `_______________________________.rds.amazonaws.com`
  - [ ] Port: `5432`
  - [ ] Database: `charity_medical`
  - [ ] Username: `_______________`
  - [ ] Password: `_______________` (stored securely)

### EC2 Instance

- [ ] **Launch EC2 Instance**
  - [ ] AMI: Ubuntu Server 22.04 LTS
  - [ ] Instance type: t3.medium (recommended) or t3.small (minimum)
  - [ ] Storage: 20 GB SSD
  - [ ] VPC: Same as RDS
  - [ ] Auto-assign Public IP: Yes

- [ ] **Configure Security Group**
  - [ ] Allow inbound SSH (port 22) from your IP
  - [ ] Allow inbound HTTP (port 80) from anywhere (0.0.0.0/0)
  - [ ] Allow inbound HTTPS (port 443) from anywhere (0.0.0.0/0)
  - [ ] Name: `charity-medical-ec2-sg`

- [ ] **Create/Download Key Pair**
  - [ ] Key pair name: `charity-medical-key`
  - [ ] Key file saved securely: `charity-medical-key.pem`

- [ ] **Note Instance Details**
  - [ ] Instance ID: `_______________`
  - [ ] Public IP: `_______________`
  - [ ] Public DNS: `_______________`

### (Optional) Elastic IP

- [ ] **Allocate Elastic IP**
  - [ ] Associate with EC2 instance
  - [ ] Note Elastic IP: `_______________`

### (Optional) Domain Name

- [ ] **Configure DNS**
  - [ ] Domain registered: `_______________`
  - [ ] A record pointing to EC2 public IP
  - [ ] DNS propagated (check with `nslookup`)

## 🚀 **Application Deployment**

### Initial Connection

- [ ] **Connect to EC2**
  ```bash
  chmod 400 charity-medical-key.pem
  ssh -i charity-medical-key.pem ubuntu@<EC2-PUBLIC-IP>
  ```

- [ ] **Update system**
  ```bash
  sudo apt-get update
  sudo apt-get upgrade -y
  ```

### Upload Application

- [ ] **Method 1: Upload via SCP**
  ```bash
  # On your local machine:
  cd charity-medical-system
  tar -czf charity-medical.tar.gz .
  scp -i charity-medical-key.pem charity-medical.tar.gz ubuntu@<EC2-IP>:~

  # On EC2:
  tar -xzf charity-medical.tar.gz
  ```

- [ ] **Method 2: Clone from Git**
  ```bash
  # On EC2:
  git clone <your-repository-url> charity-medical-system
  cd charity-medical-system
  ```

### Run Setup Script

- [ ] **Execute setup script**
  ```bash
  cd charity-medical-system
  sudo chmod +x scripts/*.sh
  sudo ./scripts/setup.sh
  ```

- [ ] **Verify setup completed successfully**
  - Check for "Setup Complete!" message
  - No errors during installation

### Configure Application

- [ ] **Edit environment variables**
  ```bash
  sudo nano /var/www/charity-medical/.env
  ```

- [ ] **Update configuration**
  ```env
  DATABASE_HOST=<RDS-ENDPOINT>
  DATABASE_PORT=5432
  DATABASE_NAME=charity_medical
  DATABASE_USER=<RDS-USERNAME>
  DATABASE_PASSWORD=<RDS-PASSWORD>

  SECRET_KEY=<generate-random-secure-key>
  DEBUG=False
  PORT=5000

  EVENT_NAME=Your Event Name Here
  AGE_THRESHOLD=40
  ```

- [ ] **Generate secure SECRET_KEY**
  ```bash
  python3 -c "import secrets; print(secrets.token_hex(32))"
  ```

### Initialize Database

- [ ] **Run database initialization**
  ```bash
  cd /var/www/charity-medical
  sudo -u charity-medical /var/www/charity-medical/venv/bin/flask init-db
  ```

- [ ] **Load sample data (for testing)**
  ```bash
  sudo -u charity-medical /var/www/charity-medical/venv/bin/flask seed-db
  ```

- [ ] **Verify database tables**
  ```bash
  psql -h <RDS-ENDPOINT> -U <USERNAME> -d charity_medical -c "\dt"
  # Should show 11 tables
  ```

### Start Services

- [ ] **Start application service**
  ```bash
  sudo systemctl start charity-medical
  sudo systemctl enable charity-medical
  sudo systemctl status charity-medical
  ```

- [ ] **Verify application is running**
  - Status should show "active (running)"

- [ ] **Start Nginx**
  ```bash
  sudo systemctl start nginx
  sudo systemctl enable nginx
  sudo systemctl status nginx
  ```

- [ ] **Verify Nginx is running**
  - Status should show "active (running)"

## ✅ **Testing**

### Health Check

- [ ] **Test health endpoint**
  ```bash
  curl http://localhost/health
  # Should return: {"status":"healthy","database":"connected"}
  ```

### Web Access

- [ ] **Access from browser**
  - Open: `http://<EC2-PUBLIC-IP>`
  - Dashboard should load

- [ ] **Test all interfaces**
  - [ ] Receptionist: `http://<EC2-PUBLIC-IP>/receptionist`
  - [ ] Doctor: `http://<EC2-PUBLIC-IP>/doctor`
  - [ ] Ultrasound: `http://<EC2-PUBLIC-IP>/ultrasound`
  - [ ] Pharmacy: `http://<EC2-PUBLIC-IP>/pharmacy`
  - [ ] Dashboard: `http://<EC2-PUBLIC-IP>/dashboard`

### Functional Testing

- [ ] **Test patient registration**
  - Register a patient under age 40
  - Verify assigned to doctor queue

- [ ] **Test patient registration (senior)**
  - Register a patient age 40+
  - Verify assigned to ultrasound queue

- [ ] **Test complete workflow**
  - Follow young patient workflow
  - Follow senior patient workflow

- [ ] **Test API endpoints**
  ```bash
  curl http://localhost/api/dashboard/stats
  curl http://localhost/api/medicines
  ```

## 🔒 **Security**

### SSL Certificate (Recommended for Production)

- [ ] **Install Certbot**
  ```bash
  sudo apt-get install certbot python3-certbot-nginx
  ```

- [ ] **Obtain certificate**
  ```bash
  sudo certbot --nginx -d <your-domain.com>
  ```

- [ ] **Verify auto-renewal**
  ```bash
  sudo certbot renew --dry-run
  ```

- [ ] **Update Nginx config for HTTPS**
  - Uncomment HTTPS section in `/etc/nginx/sites-available/charity-medical`

### Firewall

- [ ] **Verify UFW is enabled**
  ```bash
  sudo ufw status
  ```

- [ ] **Allowed ports**
  - [ ] 22 (SSH)
  - [ ] 80 (HTTP)
  - [ ] 443 (HTTPS)

### Database Security

- [ ] **RDS is not publicly accessible**
- [ ] **Strong password used**
- [ ] **Security group allows only EC2 instance**

### Application Security

- [ ] **DEBUG=False in .env**
- [ ] **SECRET_KEY is random and secure**
- [ ] **File permissions correct**
  ```bash
  sudo chown -R charity-medical:charity-medical /var/www/charity-medical
  sudo chmod 600 /var/www/charity-medical/.env
  ```

## 📊 **Monitoring & Maintenance**

### Logging

- [ ] **Configure log rotation**
  ```bash
  sudo nano /etc/logrotate.d/charity-medical
  ```

- [ ] **Check application logs**
  ```bash
  sudo journalctl -u charity-medical -f
  ```

- [ ] **Check Nginx logs**
  ```bash
  sudo tail -f /var/log/nginx/charity-medical_error.log
  ```

### Backups

- [ ] **Test backup script**
  ```bash
  sudo /var/www/charity-medical/scripts/backup.sh
  ```

- [ ] **Set up automated backups**
  ```bash
  sudo crontab -e
  # Add: 0 2 * * * /var/www/charity-medical/scripts/backup.sh
  ```

- [ ] **Configure S3 backup (optional)**
  - Uncomment S3 section in `scripts/backup.sh`
  - Configure AWS credentials
  - Create S3 bucket

### Monitoring

- [ ] **Set up CloudWatch (optional)**
  - Monitor CPU, memory, disk
  - Set up alarms for high usage

- [ ] **Set up health check monitoring**
  - Use third-party service (Pingdom, UptimeRobot)
  - Monitor `/health` endpoint

## 📝 **Documentation**

### For Your Team

- [ ] **Document access credentials**
  - EC2 SSH key location
  - RDS credentials
  - Application admin access (if added)

- [ ] **Create user guide**
  - How to use receptionist interface
  - How to use doctor interface
  - How to use ultrasound interface
  - How to use pharmacy interface
  - How to generate reports

- [ ] **Create operations guide**
  - How to restart services
  - How to check logs
  - How to restore from backup
  - Emergency contacts

### Configuration Files

- [ ] **Backup configuration**
  - Copy of `.env` (stored securely offline)
  - Copy of Nginx config
  - Copy of systemd service file

## 🎉 **Go Live**

### Final Checks

- [ ] **Load Production Data**
  - [ ] Clear sample data
  - [ ] Add real doctors
  - [ ] Add real ultrasound rooms
  - [ ] Add real medicines inventory
  - [ ] Configure event details

- [ ] **Performance Test**
  - [ ] Test with multiple concurrent users
  - [ ] Test queue auto-refresh
  - [ ] Test prescription workflow under load

- [ ] **Train Staff**
  - [ ] Receptionists trained
  - [ ] Doctors trained
  - [ ] Ultrasound technicians trained
  - [ ] Pharmacists trained
  - [ ] Dashboard users trained

- [ ] **Communication Plan**
  - [ ] Inform all staff of URLs
  - [ ] Provide quick reference guides
  - [ ] Designate IT support person

### Launch

- [ ] **Announce system is live**
- [ ] **Monitor during first event**
- [ ] **Collect feedback**
- [ ] **Document issues and resolutions**

## 🆘 **Emergency Contacts**

- **AWS Support**: _______________
- **Database Admin**: _______________
- **Application Developer**: _______________
- **Server Admin**: _______________

## 📋 **Post-Event**

- [ ] **Generate final report**
  ```bash
  # From dashboard, download CSV report
  ```

- [ ] **Backup database**
  ```bash
  sudo /var/www/charity-medical/scripts/backup.sh
  ```

- [ ] **Archive event data**
  - Save to S3 or long-term storage
  - Document lessons learned

- [ ] **Prepare for next event**
  - Review and update medicine inventory
  - Update doctor and room lists
  - Apply any improvements identified

---

## ✅ **Deployment Complete!**

**Date Deployed**: _______________
**Deployed By**: _______________
**Event Date**: _______________

**System Status**: 🟢 Live and Operational

---

*Keep this checklist for future deployments and reference.*
