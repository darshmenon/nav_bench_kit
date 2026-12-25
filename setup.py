from setuptools import setup

package_name = 'nav_bench_kit'

setup(
    name=package_name,
    version='0.1.1',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools', 'numpy', 'pillow'],
    zip_safe=True,
    maintainer='darshmenon',
    maintainer_email='darshmenon02@gmail.com',
    description='Compare navigation/exploration benchmark trials and guard shared-machine runs.',
    license='Apache-2.0',
    tests_require=['pytest'],
    entry_points={'console_scripts': ['nav_bench_kit = nav_bench_kit.cli:main']},
)
