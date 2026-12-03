// SPDX-License-Identifier: GPL-2.0
/* Exact-board platform cooling control. Only factory FAN0 tach targets can
 * be selected:600 (3600rpm) or the measured original curve. No PWM, voltage,
 * arbitrary EC writes or NVIDIA/GPL interface proxy. Own independent GPL code.
 */
#include <linux/module.h>
#include <linux/acpi.h>
#include <linux/dmi.h>
#include <linux/miscdevice.h>
#include <linux/fs.h>
#include <linux/mutex.h>
#include <linux/suspend.h>
static acpi_handle handle;
static DEFINE_MUTEX(control_lock);
static bool ready,boost_active,suspending;
static const u16 factory_targets[8]={898,830,744,675,600,600,600,600};
static int ram_read(u16 address,u8 *value)
{
 union acpi_object arg={.type=ACPI_TYPE_INTEGER};struct acpi_object_list args={.count=1,.pointer=&arg};
 unsigned long long out;acpi_status st;arg.integer.value=address;
 st=acpi_evaluate_integer(handle,"RRAM",&args,&out);
 if(ACPI_FAILURE(st)||out>255)return -EIO;*value=out;return 0;
}
static int ram_write(u16 address,u8 value)
{
 union acpi_object arg[2]={{.type=ACPI_TYPE_INTEGER},{.type=ACPI_TYPE_INTEGER}};
 struct acpi_object_list args={.count=2,.pointer=arg};unsigned long long out;acpi_status st;
 arg[0].integer.value=address;arg[1].integer.value=value;
 st=acpi_evaluate_integer(handle,"WRAM",&args,&out);
 return ACPI_SUCCESS(st)&&out==1?0:-EIO;
}
static int read_target(unsigned stage,u16 *value)
{
 u8 lo,hi;int rc=ram_read(0x5c0+stage*2,&lo);if(rc)return rc;
 rc=ram_read(0x5c1+stage*2,&hi);if(rc)return rc;*value=lo|((u16)hi<<8);return 0;
}
static int write_target(unsigned stage,u16 old,u16 target)
{
 u16 address=0x5c0+stage*2,check;int rc;
 /* Restore high first; boost low first. Intermediate values remain bounded. */
 if(target>old){rc=ram_write(address+1,target>>8);if(!rc)rc=ram_write(address,target&255);}
 else {rc=ram_write(address,target&255);if(!rc)rc=ram_write(address+1,target>>8);}
 if(!rc)rc=read_target(stage,&check);
 if(!rc&&check!=target)rc=-EIO;
 if(rc){ram_write(address+1,old>>8);ram_write(address,old&255);}
 return rc;
}
static int apply_boost(bool enabled)
{
 unsigned i;u16 value;int rc=0;
 for(i=0;i<4;i++){
  rc=read_target(i,&value);if(rc)break;
  if(value!=factory_targets[i]&&value!=600){rc=-EBUSY;break;}
  if(enabled&&value!=600)rc=write_target(i,value,600);
  else if(!enabled&&value==600)rc=write_target(i,value,factory_targets[i]);
  if(rc)break;
 }
 if(!rc){boost_active=enabled;pr_info("gf117_fan_telemetry factory-max override=%d\n",enabled);return 0;}
 if(enabled){
  for(i=0;i<4;i++)if(!read_target(i,&value)&&value==600)write_target(i,value,factory_targets[i]);
  boost_active=false;
 }
 pr_err("gf117_fan_telemetry override failed=%d; no unknown target overwritten\n",rc);return rc;
}
static int boost_set(const char *text,const struct kernel_param *param)
{
 bool enabled;int rc=kstrtobool(text,&enabled);if(rc)return rc;
 mutex_lock(&control_lock);
 if(!ready||suspending)rc=-EBUSY;
 else rc=apply_boost(enabled);
 mutex_unlock(&control_lock);return rc;
}
static int curve_get(char *text,const struct kernel_param *param)
{
 unsigned i;u16 value;int rc,length=0;
 mutex_lock(&control_lock);
 for(i=0;i<8;i++){rc=read_target(i,&value);if(rc){mutex_unlock(&control_lock);return rc;}length+=scnprintf(text+length,PAGE_SIZE-length,"%u%s",value,i==7?"\n":",");}
 mutex_unlock(&control_lock);return length;
}
static const struct kernel_param_ops curve_ops={.get=curve_get};
module_param_cb(curve_targets,&curve_ops,NULL,0444);
static int boost_get(char *text,const struct kernel_param *param){return scnprintf(text,PAGE_SIZE,"%d\n",boost_active);}
static const struct kernel_param_ops boost_ops={.set=boost_set,.get=boost_get};
module_param_cb(fan_boost,&boost_ops,NULL,0600);
MODULE_PARM_DESC(fan_boost,"Exact-board factory fastest tach target only;0 restores measured original curve");
static ssize_t fan_read(struct file *file,char __user *user,size_t size,loff_t *offset)
{
 char text[224];unsigned long long raw,code;u8 ec;int length;
 if(*offset)return 0;
 if(ACPI_FAILURE(acpi_evaluate_integer(handle,"F0TS",NULL,&raw))||
    ACPI_FAILURE(acpi_evaluate_integer(handle,"F0CS",NULL,&code))||ec_read(0xec,&ec))return -EIO;
 length=scnprintf(text,sizeof(text),"{\"fan0_raw\":%llu,\"fan0_firmware_rpm\":%llu,\"fan0_stage\":%llu,\"ec_ec\":%u,\"factory_max_override\":%d}\n",raw,raw?(36000/raw)*60:0,code,ec,boost_active);
 return simple_read_from_buffer(user,size,offset,text,length);
}
static const struct file_operations ops={.owner=THIS_MODULE,.read=fan_read,.open=nonseekable_open};
static struct miscdevice device={.minor=MISC_DYNAMIC_MINOR,.name="gf117_fan_telemetry",.fops=&ops,.mode=0444};
static int pm_event(struct notifier_block *block,unsigned long action,void *unused)
{
 mutex_lock(&control_lock);
 if(action==PM_SUSPEND_PREPARE||action==PM_HIBERNATION_PREPARE){suspending=true;if(boost_active)apply_boost(false);}
 else if(action==PM_POST_SUSPEND||action==PM_POST_HIBERNATION)suspending=false;
 mutex_unlock(&control_lock);return NOTIFY_OK;
}
static struct notifier_block pm_notifier={.notifier_call=pm_event};
static int __init telemetry_init(void)
{
 unsigned i;u16 value;int rc;bool leftover=false;
 if(!dmi_match(DMI_SYS_VENDOR,"Acer")||!dmi_match(DMI_PRODUCT_NAME,"Aspire E1-772G"))return -ENODEV;
 if(ACPI_FAILURE(acpi_get_handle(NULL,"\\_SB.PCI0.LPCB.EC0",&handle)))return -ENODEV;
 for(i=0;i<8;i++){
  rc=read_target(i,&value);if(rc)return rc;
  if(value!=factory_targets[i]&&!(i<4&&value==600))return -EINVAL;
  if(i<4&&value==600)leftover=true;
 }
 boost_active=leftover;
 rc=misc_register(&device);if(rc)return rc;
 rc=register_pm_notifier(&pm_notifier);if(rc){misc_deregister(&device);return rc;}
 ready=true;return 0;
}
static void __exit telemetry_exit(void)
{
 unregister_pm_notifier(&pm_notifier);
 mutex_lock(&control_lock);ready=false;if(boost_active)apply_boost(false);mutex_unlock(&control_lock);
 misc_deregister(&device);
}
module_init(telemetry_init);module_exit(telemetry_exit);
MODULE_LICENSE("GPL");MODULE_DESCRIPTION("Acer E1-772G factory-max fan cooling and telemetry, measured curve restore");
