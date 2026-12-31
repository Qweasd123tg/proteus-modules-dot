
w-child-noop/probe:     file format elf64-x86-64


Disassembly of section .text:

000000000027b650 <<gpui::app::App as gpui::AppContext>::update_entity::<main::ContentView, bool, <main::ContentView>::reuse_child::{closure#0}>::{closure#0}>:
  27b650:	55                   	push   %rbp
  27b651:	41 57                	push   %r15
  27b653:	41 56                	push   %r14
  27b655:	41 55                	push   %r13
  27b657:	41 54                	push   %r12
  27b659:	53                   	push   %rbx
  27b65a:	48 83 ec 38          	sub    $0x38,%rsp
  27b65e:	48 8b 07             	mov    (%rdi),%rax
  27b661:	4c 8b 38             	mov    (%rax),%r15
  27b664:	48 c7 00 00 00 00 00 	movq   $0x0,(%rax)
  27b66b:	4d 85 ff             	test   %r15,%r15
  27b66e:	0f 84 cf 00 00 00    	je     27b743 <<gpui::app::App as gpui::AppContext>::update_entity::<main::ContentView, bool, <main::ContentView>::reuse_child::{closure#0}>::{closure#0}+0xf3>
  27b674:	49 89 ce             	mov    %rcx,%r14
  27b677:	49 89 f4             	mov    %rsi,%r12
  27b67a:	48 89 fb             	mov    %rdi,%rbx
  27b67d:	4c 89 7c 24 08       	mov    %r15,0x8(%rsp)
  27b682:	48 8d 7c 24 10       	lea    0x10(%rsp),%rdi
  27b687:	ff 52 18             	call   *0x18(%rdx)
  27b68a:	66 0f 6f 44 24 10    	movdqa 0x10(%rsp),%xmm0
  27b690:	66 0f 74 05 88 90 e8 	pcmpeqb -0x176f78(%rip),%xmm0        # 104720 <anon.c3f828600c3f4b5e7ce1d7411470475e.11.llvm.17162167462459250095>
  27b697:	ff 
  27b698:	66 0f d7 c0          	pmovmskb %xmm0,%eax
  27b69c:	3d ff ff 00 00       	cmp    $0xffff,%eax
  27b6a1:	0f 85 a9 00 00 00    	jne    27b750 <<gpui::app::App as gpui::AppContext>::update_entity::<main::ContentView, bool, <main::ContentView>::reuse_child::{closure#0}>::{closure#0}+0x100>
  27b6a7:	48 8b 73 08          	mov    0x8(%rbx),%rsi
  27b6ab:	48 8d 7c 24 10       	lea    0x10(%rsp),%rdi
  27b6b0:	ff 15 1a 8d 66 00    	call   *0x668d1a(%rip)        # 8e43d0 <_DYNAMIC+0x478>
  27b6b6:	8b 6c 24 10          	mov    0x10(%rsp),%ebp
  27b6ba:	44 8b 6c 24 14       	mov    0x14(%rsp),%r13d
  27b6bf:	48 8b 54 24 18       	mov    0x18(%rsp),%rdx
  27b6c4:	49 8b 44 24 20       	mov    0x20(%r12),%rax
  27b6c9:	0f b6 48 28          	movzbl 0x28(%rax),%ecx
  27b6cd:	c6 40 28 00          	movb   $0x0,0x28(%rax)
  27b6d1:	80 f9 01             	cmp    $0x1,%cl
  27b6d4:	75 09                	jne    27b6df <<gpui::app::App as gpui::AppContext>::update_entity::<main::ContentView, bool, <main::ContentView>::reuse_child::{closure#0}>::{closure#0}+0x8f>
  27b6d6:	64 48 ff 04 25 18 fe 	incq   %fs:0xfffffffffffffe18
  27b6dd:	ff ff 
  27b6df:	48 89 14 24          	mov    %rdx,(%rsp)
  27b6e3:	49 8b 44 24 18       	mov    0x18(%r12),%rax
  27b6e8:	49 83 c4 18          	add    $0x18,%r12
  27b6ec:	f0 48 ff 08          	lock decq (%rax)
  27b6f0:	75 08                	jne    27b6fa <<gpui::app::App as gpui::AppContext>::update_entity::<main::ContentView, bool, <main::ContentView>::reuse_child::{closure#0}>::{closure#0}+0xaa>
  27b6f2:	4c 89 e7             	mov    %r12,%rdi
  27b6f5:	e8 f6 f7 01 00       	call   29aef0 <<alloc::sync::Arc<main::Content>>::drop_slow>
  27b6fa:	4d 89 3c 24          	mov    %r15,(%r12)
  27b6fe:	4c 89 f7             	mov    %r14,%rdi
  27b701:	89 ee                	mov    %ebp,%esi
  27b703:	44 89 ea             	mov    %r13d,%edx
  27b706:	ff 15 04 8e 66 00    	call   *0x668e04(%rip)        # 8e4510 <_DYNAMIC+0x5b8>
  27b70c:	48 8b 3c 24          	mov    (%rsp),%rdi
  27b710:	48 83 ff ff          	cmp    $0xffffffffffffffff,%rdi
  27b714:	74 17                	je     27b72d <<gpui::app::App as gpui::AppContext>::update_entity::<main::ContentView, bool, <main::ContentView>::reuse_child::{closure#0}>::{closure#0}+0xdd>
  27b716:	f0 48 ff 4f 08       	lock decq 0x8(%rdi)
  27b71b:	75 10                	jne    27b72d <<gpui::app::App as gpui::AppContext>::update_entity::<main::ContentView, bool, <main::ContentView>::reuse_child::{closure#0}>::{closure#0}+0xdd>
  27b71d:	be 50 00 00 00       	mov    $0x50,%esi
  27b722:	ba 08 00 00 00       	mov    $0x8,%edx
  27b727:	ff 15 8b 8a 66 00    	call   *0x668a8b(%rip)        # 8e41b8 <_DYNAMIC+0x260>
  27b72d:	48 8b 43 10          	mov    0x10(%rbx),%rax
  27b731:	c6 00 01             	movb   $0x1,(%rax)
  27b734:	48 83 c4 38          	add    $0x38,%rsp
  27b738:	5b                   	pop    %rbx
  27b739:	41 5c                	pop    %r12
  27b73b:	41 5d                	pop    %r13
  27b73d:	41 5e                	pop    %r14
  27b73f:	41 5f                	pop    %r15
  27b741:	5d                   	pop    %rbp
  27b742:	c3                   	ret
  27b743:	48 8d 3d 66 be 61 00 	lea    0x61be66(%rip),%rdi        # 8975b0 <anon.64a6f6f8ae4ecabfc4f6f3d29c04af90.10.llvm.9119464787110232047+0x158>
  27b74a:	ff 15 d0 8c 66 00    	call   *0x668cd0(%rip)        # 8e4420 <_DYNAMIC+0x4c8>
  27b750:	48 8d 3d 71 be 61 00 	lea    0x61be71(%rip),%rdi        # 8975c8 <anon.64a6f6f8ae4ecabfc4f6f3d29c04af90.10.llvm.9119464787110232047+0x170>
  27b757:	ff 15 c3 8c 66 00    	call   *0x668cc3(%rip)        # 8e4420 <_DYNAMIC+0x4c8>
  27b75d:	0f 0b                	ud2
  27b75f:	48 89 c3             	mov    %rax,%rbx
  27b762:	4d 89 3c 24          	mov    %r15,(%r12)
  27b766:	eb 03                	jmp    27b76b <<gpui::app::App as gpui::AppContext>::update_entity::<main::ContentView, bool, <main::ContentView>::reuse_child::{closure#0}>::{closure#0}+0x11b>
  27b768:	48 89 c3             	mov    %rax,%rbx
  27b76b:	48 83 3c 24 ff       	cmpq   $0xffffffffffffffff,(%rsp)
  27b770:	74 3a                	je     27b7ac <<gpui::app::App as gpui::AppContext>::update_entity::<main::ContentView, bool, <main::ContentView>::reuse_child::{closure#0}>::{closure#0}+0x15c>
  27b772:	48 8b 04 24          	mov    (%rsp),%rax
  27b776:	f0 48 ff 48 08       	lock decq 0x8(%rax)
  27b77b:	75 2f                	jne    27b7ac <<gpui::app::App as gpui::AppContext>::update_entity::<main::ContentView, bool, <main::ContentView>::reuse_child::{closure#0}>::{closure#0}+0x15c>
  27b77d:	be 50 00 00 00       	mov    $0x50,%esi
  27b782:	ba 08 00 00 00       	mov    $0x8,%edx
  27b787:	48 8b 3c 24          	mov    (%rsp),%rdi
  27b78b:	ff 15 27 8a 66 00    	call   *0x668a27(%rip)        # 8e41b8 <_DYNAMIC+0x260>
  27b791:	48 89 df             	mov    %rbx,%rdi
  27b794:	e8 07 a5 61 00       	call   895ca0 <_Unwind_Resume@plt>
  27b799:	48 89 c3             	mov    %rax,%rbx
  27b79c:	f0 49 ff 0f          	lock decq (%r15)
  27b7a0:	75 0a                	jne    27b7ac <<gpui::app::App as gpui::AppContext>::update_entity::<main::ContentView, bool, <main::ContentView>::reuse_child::{closure#0}>::{closure#0}+0x15c>
  27b7a2:	48 8d 7c 24 08       	lea    0x8(%rsp),%rdi
  27b7a7:	e8 44 f7 01 00       	call   29aef0 <<alloc::sync::Arc<main::Content>>::drop_slow>
  27b7ac:	48 89 df             	mov    %rbx,%rdi
  27b7af:	e8 ec a4 61 00       	call   895ca0 <_Unwind_Resume@plt>
  27b7b4:	ff 15 2e 8a 66 00    	call   *0x668a2e(%rip)        # 8e41e8 <_DYNAMIC+0x290>
  27b7ba:	cc                   	int3
  27b7bb:	cc                   	int3
  27b7bc:	cc                   	int3
  27b7bd:	cc                   	int3
  27b7be:	cc                   	int3
  27b7bf:	cc                   	int3

000000000027b7c0 <<gpui::app::App as gpui::AppContext>::update_entity::<main::ContentView, (), main::old::{closure#0}>::{closure#0}>:
  27b7c0:	55                   	push   %rbp
  27b7c1:	41 57                	push   %r15
  27b7c3:	41 56                	push   %r14
  27b7c5:	41 55                	push   %r13
  27b7c7:	41 54                	push   %r12
  27b7c9:	53                   	push   %rbx
  27b7ca:	48 83 ec 38          	sub    $0x38,%rsp
  27b7ce:	48 89 3c 24          	mov    %rdi,(%rsp)
  27b7d2:	48 8b 07             	mov    (%rdi),%rax
  27b7d5:	4c 8b 20             	mov    (%rax),%r12
  27b7d8:	48 8b 68 08          	mov    0x8(%rax),%rbp
  27b7dc:	4c 8b 68 18          	mov    0x18(%rax),%r13
  27b7e0:	48 8b 58 20          	mov    0x20(%rax),%rbx
  27b7e4:	4c 8b 70 28          	mov    0x28(%rax),%r14
  27b7e8:	48 c7 00 00 00 00 00 	movq   $0x0,(%rax)
  27b7ef:	4d 85 e4             	test   %r12,%r12
  27b7f2:	0f 84 f9 00 00 00    	je     27b8f1 <<gpui::app::App as gpui::AppContext>::update_entity::<main::ContentView, (), main::old::{closure#0}>::{closure#0}+0x131>
  27b7f8:	49 89 f7             	mov    %rsi,%r15
  27b7fb:	48 89 4c 24 08       	mov    %rcx,0x8(%rsp)
  27b800:	48 8d 7c 24 10       	lea    0x10(%rsp),%rdi
  27b805:	ff 52 18             	call   *0x18(%rdx)
  27b808:	66 0f 6f 44 24 10    	movdqa 0x10(%rsp),%xmm0
  27b80e:	66 0f 74 05 0a 8f e8 	pcmpeqb -0x1770f6(%rip),%xmm0        # 104720 <anon.c3f828600c3f4b5e7ce1d7411470475e.11.llvm.17162167462459250095>
  27b815:	ff 
  27b816:	66 0f d7 c0          	pmovmskb %xmm0,%eax
  27b81a:	3d ff ff 00 00       	cmp    $0xffff,%eax
  27b81f:	0f 85 d9 00 00 00    	jne    27b8fe <<gpui::app::App as gpui::AppContext>::update_entity::<main::ContentView, (), main::old::{closure#0}>::{closure#0}+0x13e>
  27b825:	48 8b 04 24          	mov    (%rsp),%rax
  27b829:	48 8b 70 08          	mov    0x8(%rax),%rsi
  27b82d:	48 8d 7c 24 18       	lea    0x18(%rsp),%rdi
  27b832:	ff 15 98 8b 66 00    	call   *0x668b98(%rip)        # 8e43d0 <_DYNAMIC+0x478>
  27b838:	49 8b 34 24          	mov    (%r12),%rsi
  27b83c:	48 85 f6             	test   %rsi,%rsi
  27b83f:	74 09                	je     27b84a <<gpui::app::App as gpui::AppContext>::update_entity::<main::ContentView, (), main::old::{closure#0}>::{closure#0}+0x8a>
  27b841:	49 8d 7f 20          	lea    0x20(%r15),%rdi
  27b845:	e8 f6 f3 01 00       	call   29ac40 <<main::ui::layout_readiness::Token>::set_parent>
  27b84a:	49 8b 7f 18          	mov    0x18(%r15),%rdi
  27b84e:	48 83 c7 10          	add    $0x10,%rdi
  27b852:	49 8b 0e             	mov    (%r14),%rcx
  27b855:	4d 8b 46 08          	mov    0x8(%r14),%r8
  27b859:	4c 8b 4d 00          	mov    0x0(%rbp),%r9
  27b85d:	4c 89 ee             	mov    %r13,%rsi
  27b860:	48 89 da             	mov    %rbx,%rdx
  27b863:	e8 28 ca ff ff       	call   278290 <main::updated_content::<&alloc::sync::Arc<serde_json::value::Value>, &str, <alloc::sync::Arc<serde_json::value::Value> as core::clone::Clone>::clone>>
  27b868:	49 89 c4             	mov    %rax,%r12
  27b86b:	48 85 c0             	test   %rax,%rax
  27b86e:	74 45                	je     27b8b5 <<gpui::app::App as gpui::AppContext>::update_entity::<main::ContentView, (), main::old::{closure#0}>::{closure#0}+0xf5>
  27b870:	49 8b 47 20          	mov    0x20(%r15),%rax
  27b874:	49 83 c7 18          	add    $0x18,%r15
  27b878:	0f b6 48 28          	movzbl 0x28(%rax),%ecx
  27b87c:	c6 40 28 00          	movb   $0x0,0x28(%rax)
  27b880:	80 f9 01             	cmp    $0x1,%cl
  27b883:	75 09                	jne    27b88e <<gpui::app::App as gpui::AppContext>::update_entity::<main::ContentView, (), main::old::{closure#0}>::{closure#0}+0xce>
  27b885:	64 48 ff 04 25 18 fe 	incq   %fs:0xfffffffffffffe18
  27b88c:	ff ff 
  27b88e:	49 8b 07             	mov    (%r15),%rax
  27b891:	f0 48 ff 08          	lock decq (%rax)
  27b895:	75 08                	jne    27b89f <<gpui::app::App as gpui::AppContext>::update_entity::<main::ContentView, (), main::old::{closure#0}>::{closure#0}+0xdf>
  27b897:	4c 89 ff             	mov    %r15,%rdi
  27b89a:	e8 51 f6 01 00       	call   29aef0 <<alloc::sync::Arc<main::Content>>::drop_slow>
  27b89f:	4d 89 27             	mov    %r12,(%r15)
  27b8a2:	8b 74 24 18          	mov    0x18(%rsp),%esi
  27b8a6:	8b 54 24 1c          	mov    0x1c(%rsp),%edx
  27b8aa:	48 8b 7c 24 08       	mov    0x8(%rsp),%rdi
  27b8af:	ff 15 5b 8c 66 00    	call   *0x668c5b(%rip)        # 8e4510 <_DYNAMIC+0x5b8>
  27b8b5:	48 8b 7c 24 20       	mov    0x20(%rsp),%rdi
  27b8ba:	48 83 ff ff          	cmp    $0xffffffffffffffff,%rdi
  27b8be:	74 17                	je     27b8d7 <<gpui::app::App as gpui::AppContext>::update_entity::<main::ContentView, (), main::old::{closure#0}>::{closure#0}+0x117>
  27b8c0:	f0 48 ff 4f 08       	lock decq 0x8(%rdi)
  27b8c5:	75 10                	jne    27b8d7 <<gpui::app::App as gpui::AppContext>::update_entity::<main::ContentView, (), main::old::{closure#0}>::{closure#0}+0x117>
  27b8c7:	be 50 00 00 00       	mov    $0x50,%esi
  27b8cc:	ba 08 00 00 00       	mov    $0x8,%edx
  27b8d1:	ff 15 e1 88 66 00    	call   *0x6688e1(%rip)        # 8e41b8 <_DYNAMIC+0x260>
  27b8d7:	48 8b 04 24          	mov    (%rsp),%rax
  27b8db:	48 8b 40 10          	mov    0x10(%rax),%rax
  27b8df:	c6 00 01             	movb   $0x1,(%rax)
  27b8e2:	48 83 c4 38          	add    $0x38,%rsp
  27b8e6:	5b                   	pop    %rbx
  27b8e7:	41 5c                	pop    %r12
  27b8e9:	41 5d                	pop    %r13
  27b8eb:	41 5e                	pop    %r14
  27b8ed:	41 5f                	pop    %r15
  27b8ef:	5d                   	pop    %rbp
