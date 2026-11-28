// Package compiler 是 Code CIN 语言的 Go 版编译器 (Python codecin/cin.py 的忠实移植)。
// 它将 CIN 源码编译为 ir.Program, 与 Python CINCompiler 的产物逐字节一致。
package compiler

import (
	"math"

	"codecin-native/ir"
)

// ---------------- 类型系统 ----------------

// TypeKind 类型类别。
type TypeKind uint8

const (
	kInt TypeKind = iota
	kFloat
	kBool
	kString
	kVoid
	kStruct
	kArray
	kPtrArray
)

// Type 表示一个 CIN 类型。等价于 Python 侧的元组表示:
//
//	int/float/bool/string/void  -> Kind 对应标量
//	('struct', Name)            -> kStruct
//	('array', elem, size)       -> kArray
//	('ptrarray', elem)          -> kPtrArray
type Type struct {
	Kind TypeKind
	Elem *Type
	Size int
	Name string
}

func scalarT(k TypeKind) *Type { return &Type{Kind: k} }

func isFixedArray(t *Type) bool { return t != nil && t.Kind == kArray }
func isPtrArray(t *Type) bool   { return t != nil && t.Kind == kPtrArray }
func isStruct(t *Type) bool     { return t != nil && t.Kind == kStruct }
func isScalar(t *Type) bool {
	return t != nil && (t.Kind == kInt || t.Kind == kFloat || t.Kind == kBool ||
		t.Kind == kString || t.Kind == kVoid)
}

func typeSlots(t *Type) int {
	if isFixedArray(t) {
		return t.Size * typeSlots(t.Elem)
	}
	return 1
}

func typeName(t *Type) string {
	if t == nil {
		return "nil"
	}
	switch t.Kind {
	case kInt:
		return "int"
	case kFloat:
		return "float"
	case kBool:
		return "bool"
	case kString:
		return "string"
	case kVoid:
		return "void"
	case kStruct:
		return t.Name
	case kArray:
		return typeName(t.Elem) + "[]"
	case kPtrArray:
		return typeName(t.Elem) + "[]"
	}
	return "?"
}

// ---------------- AST ----------------

// Node 是 AST 节点 (等价于 Python 侧的位置元组)。
type Node struct {
	Kind string // num/bool/str/var/call/binop/not/bitnot/neg/preinc/predec/postinc/postdec/cond/member/index
	//        block/return/if/while/for/rangefor/dowhile/switch/break/continue/decl/cpu/assert/expr
	//        declitem/case/caseval/caserange/arraylit
	Num        float64
	Ival       int64
	IsFloat    bool
	Bool       bool
	Str        string
	Name       string
	Op         string
	A, B, C, D *Node
	List       []*Node
	Int        int
	Type       *Type
	Filename   string
	// 数组字面量: Is2D=false 时 ArrayLit[0] 为元素; Is2D=true 时 ArrayLit 为行。
	ArrayLit [][]*Node
	Is2D     bool
	// cpu 语句操作数 (kind, value) 对。
	Operands [][2]string

	// Alts 仅用于 Kind=="case": case 备选列表, 每项为 caseval (A=常量表达式)
	// 或 caserange (A=low, B=high); Alts==nil 表示 default 分支。case 的语句体
	// 仍放在 List 中。RangeID 仅用于 Kind=="rangefor": 隐藏局部名
	// $rf<id>p / $rf<id>e 的 id (自增序号, 与 Python 侧 _range_id 一致 ->
	// 保证两编译器的栈槽布局相同)。
	Alts    []*Node // case 备选; nil = default
	RangeID int     // rangefor 的隐藏局部名序号
}

// DeclItem 一条变量声明 (name, type, init, arrayLit)。
type DeclItem struct {
	Name     string
	Type     *Type
	Init     *Node
	ArrayLit *Node
}

// ---------------- 编译期命名常量 (const) ----------------

// constKind 是 const 常量的值类别, 与声明时的类型一一对应。
type constKind uint8

const (
	cInt constKind = iota
	cFloat
	cBool
	cString
)

// constDef 是一个 `const <类型> 名字 = <常量表达式>` 声明的常量。
//
// 命名常量是**纯编译期**对象: 不占数据段、不产生初始化指令, 因此可以出现在
// 数组维度、全局初始化器与任意表达式里 (与 Python 侧 self.consts 对齐)。
type constDef struct {
	kind constKind
	i    int64
	f    float64
	b    bool
	s    string
}

// typ 返回常量的 CIN 类型。
func (v constDef) typ() *Type {
	switch v.kind {
	case cFloat:
		return scalarT(kFloat)
	case cBool:
		return scalarT(kBool)
	case cString:
		return scalarT(kString)
	}
	return scalarT(kInt)
}

// raw 返回常量作为机器字的表示: 整数/布尔直接给值, 浮点给 IEEE-754 位模式。
// 字符串常量没有机器字表示, 得由调用方取数据段地址 (见 genVarValue)。
func (v constDef) raw() int64 {
	switch v.kind {
	case cFloat:
		return int64(math.Float64bits(v.f))
	case cBool:
		if v.b {
			return 1
		}
		return 0
	}
	return v.i
}

// ---------------- 编译上下文 ----------------

// compiler 持有整个编译过程的可变状态。
type compiler struct {
	// 词法/语法产物
	structs   map[string]*StructDef
	functions map[string]*FuncDef
	globals   []*GlobalVar
	enums     map[string]int64    // 枚举成员 -> 编译期整数常量 (来自 parser)
	consts    map[string]constDef // const 命名常量 -> 类型 + 值 (来自 parser)

	// 代码生成状态
	res      *ir.Program
	dataPtr  int
	heapStr  map[string]int
	filename string
	bounds   bool

	// err 是粘性的首个编译错误 (语义错误不再被静默吞掉, 由 Compile 统一返回)。
	// 见 docs/SUGGESTIONS.md §3.1.4: 旧实现在语义错误分支只 return/continue,
	// 会漏发射指令并带着上一次的 x0 继续生成, 产出静默错误的字节码。
	err error

	// 函数生成上下文
	funcDef      *FuncDef
	locals       map[string]localVar
	frameBytes   int
	breakLbls    []string
	continueLbls []string
	labelCounter int
	globalsSym   map[string]globalVar
}

type localVar struct {
	t       *Type
	off     int
	isBlock bool
}

type globalVar struct {
	t       *Type
	addr    int
	isBlock bool
}

// StructDef struct 定义。
type StructDef struct {
	name      string
	fields    []fieldDef
	offsets   map[string]int
	sizeSlots int
}

type fieldDef struct {
	name string
	t    *Type
}

// FuncDef 函数定义。
type FuncDef struct {
	name    string
	params  []paramDef
	retType *Type
	body    []*Node
	line    int
}

type paramDef struct {
	name string
	t    *Type
}

// GlobalVar 全局变量。
type GlobalVar struct {
	name     string
	t        *Type
	addr     int
	init     *Node
	arrayLit *Node
}

// newCompiler 构建编译器。
func newCompiler(filename string, bounds bool) *compiler {
	return &compiler{
		structs:   map[string]*StructDef{},
		functions: map[string]*FuncDef{},
		globals:   []*GlobalVar{},
		res: &ir.Program{
			Labels:     map[string]int{},
			DataLabels: map[string]int{},
		},
		enums:      map[string]int64{},
		consts:     map[string]constDef{},
		heapStr:    map[string]int{},
		filename:   filename,
		bounds:     bounds,
		locals:     map[string]localVar{},
		globalsSym: map[string]globalVar{},
	}
}
