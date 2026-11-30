/* 兼容壳：老代码写 #include "embodied.h"。
 *
 * 真正的接口在 ../libembodied/include/libembodied.h，ABI 数据形状在同目录的
 * embodied_uapi.h。这里只做转发，不重复定义任何结构体或常量，避免两份真源。
 */
#ifndef WL_EMBODIED_H
#define WL_EMBODIED_H
#include "../../libembodied/include/libembodied.h"
#endif
