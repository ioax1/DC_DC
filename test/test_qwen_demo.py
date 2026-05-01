from test.qwenapitest_demo import call_qwen


def main():
    result = call_qwen('请仅回复：QWEN测试成功')
    assert result['status'] in {'success', 'error'}
    print(result['status'])
    if result['status'] == 'success':
        assert 'content' in result
        print(result['content'])
    else:
        print(result.get('message', ''))
        print(result.get('detail', ''))


if __name__ == '__main__':
    main()

