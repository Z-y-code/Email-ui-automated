# -*- coding: utf-8 -*-
"""POM 页面对象层：一个页面一个类，仅描述业务，不直接操作元素。

示例::

    from pages.login_page import LoginPage

    page_obj = LoginPage(page)
    page_obj.login("admin", "******")
"""